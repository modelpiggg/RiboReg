from __future__ import annotations

from contextlib import asynccontextmanager
from functools import lru_cache
import hashlib
import hmac
import logging
import os
from pathlib import Path
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, unquote
from uuid import uuid4
from alembic import command
from alembic.config import Config
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, select, func
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from riboreg_platform_core.application.artifact_service import store_artifact
from riboreg_platform_core.application.report_service import build_analysis_report
from riboreg_platform_core.application.analysis_service import run_analysis
from riboreg_platform_core.application.project_service import (
    create_project, create_sample, list_projects, list_samples, list_sequences, save_fasta,
)
from riboreg_platform_core.application.structure_mapping_service import (
    list_structure_assets, persist_mapping_selection, save_structure_asset,
)
from riboreg_platform_core.application.rbp_evidence_service import (
    associate_sample, evidence_detail, search_evidence, search_for_sample,
)
from riboreg_platform_core.application.reference_motif_service import import_srsf9_reference_motif, motif_metadata
from riboreg_platform_core.infrastructure.database import database_path, immediate_transaction, make_engine, session_factory, transaction
from riboreg_platform_core.infrastructure.models import (
    AnalysisResult, AnalysisTask, Artifact, DataSourceRecord, LocalFilesystemStorage, Project, RNASample,
    SequenceVersion, StructureAsset, StructureMappingSelection, SampleEvidenceLink, EvidenceDataset, ReferenceMotif,
    Workspace,
)
from riboreg_platform_core.infrastructure.task_queue import SQLiteTaskQueue
from riboreg_api.workspace_security import (
    COOKIE_NAME, allowed_origins, current_workspace_id, digest, is_public_read,
    issue_workspace, max_file_bytes, max_projects, retention_days, safe_cookie, workspace_storage_bytes,
)

ROOT = Path(__file__).resolve().parents[4]
logger = logging.getLogger("riboreg.audit")


def _iso_utc(value: datetime | None) -> str | None:
    """Serialize application UTC datetimes with an explicit timezone marker.

    SQLite returns naive values even though the application stores them as UTC.
    Treat those as UTC and normalize aware values before emitting the API value.
    """
    if value is None:
        return None
    normalized = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    return normalized.isoformat(timespec="microseconds").replace("+00:00", "Z")


def _attachment_content_disposition(filename: str) -> str:
    """Return an ASCII-safe header plus RFC 5987 UTF-8 filename for downloads."""
    fallback = "".join(char if 32 <= ord(char) < 127 and char not in '"\\;%<>=' else "_" for char in filename)
    fallback = fallback or "download"
    encoded = quote(filename.encode("utf-8"), safe="!#$&+-.^_`|~")
    return f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{encoded}"


def migrate_database() -> None:
    path = database_path()
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path.as_posix()}")
    command.upgrade(config, "head")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if os.environ.get("RIBOREG_ENV", "").lower() == "production":
        admin_token = os.environ.get("RIBOREG_ADMIN_TOKEN", "")
        if len(admin_token) < 32 or not os.environ.get("RIBOREG_PUBLIC_ORIGINS", "").strip():
            raise RuntimeError("Production requires a 32+ character admin token and an explicit public origin.")
    if os.environ.get("RIBOREG_AUTO_MIGRATE", "").lower() in {"1", "true", "yes"}:
        migrate_database()
    yield


app = FastAPI(title="RiboReg API", version="0.1.0-alpha.1", lifespan=lifespan)

_request_buckets: dict[tuple[str, str], list[float]] = {}
_PUBLIC_REQUEST_LIMIT_PER_MINUTE = 240
_WORKSPACE_API_REQUEST_LIMIT_PER_MINUTE = 240
_CLIENT_API_REQUEST_LIMIT_PER_MINUTE = 1200
_UPLOAD_REQUEST_LIMIT_PER_MINUTE = 12


@app.middleware("http")
async def visitor_security(request: Request, call_next):
    path, method = request.url.path, request.method.upper()
    request.state.workspace_id = None
    request.state.csrf_token = None
    if path.startswith("/api/"):
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > 26 * 1024 * 1024:
                    return JSONResponse(status_code=413, content={"detail": "请求体超过 26 MiB 上限。"})
            except ValueError:
                return JSONResponse(status_code=400, content={"detail": "Content-Length 无效。"})
        if path in {"/api/v1/visitor/session", "/api/v1/healthz"} or is_public_read(path, method):
            client = request.client.host if request.client else "unknown"
            bucket_key = (client, "public")
            now = time.monotonic()
            hits = [stamp for stamp in _request_buckets.get(bucket_key, []) if now - stamp < 60]
            if len(hits) >= _PUBLIC_REQUEST_LIMIT_PER_MINUTE:
                return JSONResponse(status_code=429, headers={"Retry-After": "60"}, content={"detail": "请求较多，请稍后再试。"})
            hits.append(now)
            _request_buckets[bucket_key] = hits
        elif path in {"/api/v1/reference-motifs/cisbp-rna/M00087_2.00/import", "/api/v1/rbp/datasets/ENCFF613UUR/import"}:
            configured = os.environ.get("RIBOREG_ADMIN_TOKEN", "")
            supplied = request.headers.get("x-riboreg-admin-token", "")
            if not configured or not supplied or not hmac.compare_digest(configured, supplied):
                return JSONResponse(status_code=404, content={"detail": "Not Found"})
        else:
            raw = request.cookies.get(COOKIE_NAME, "")
            if not raw:
                return JSONResponse(status_code=401, content={"detail": "请先初始化访客工作空间。"})
            refreshed_cookie = False
            with session_factory(database_engine())() as session:
                workspace = session.scalar(select(Workspace).where(Workspace.token_hash == digest(raw)))
                if not workspace or workspace.is_legacy or workspace.expires_at <= __import__("datetime").datetime.utcnow():
                    return JSONResponse(status_code=401, content={"detail": "访客工作空间已失效，请刷新页面重新创建。"})
                request.state.workspace_id = workspace.workspace_id
                request.state.csrf_token = workspace.csrf_token or ""
                now = __import__("datetime").datetime.utcnow()
                if now - workspace.last_seen_at > timedelta(hours=1):
                    workspace.last_seen_at = now
                    workspace.expires_at = now + timedelta(days=retention_days())
                    session.commit()
                    refreshed_cookie = True
            if method not in {"GET", "HEAD", "OPTIONS"}:
                origin = request.headers.get("origin")
                actual = f"{request.url.scheme}://{request.url.netloc}".rstrip("/")
                origins = allowed_origins()
                if origin and origin.rstrip("/") != actual and origin.rstrip("/") not in origins:
                    return JSONResponse(status_code=403, content={"detail": "请求来源不受信任。"})
                csrf = request.headers.get("x-csrf-token", "")
                expected_csrf = request.state.csrf_token
                if not csrf or not expected_csrf or not hmac.compare_digest(csrf, expected_csrf):
                    return JSONResponse(status_code=403, content={"detail": "请求校验失败，请刷新页面后重试。"})
            client = request.client.host if request.client else "unknown"
            is_file_upload = method in {"POST", "PUT", "PATCH"} and (
                "upload" in path or path.endswith("/structures") or path == "/api/v1/artifacts"
            )
            now = time.monotonic()
            buckets = (
                [((client, "upload"), _UPLOAD_REQUEST_LIMIT_PER_MINUTE)]
                if is_file_upload
                else [
                    ((request.state.workspace_id, "api"), _WORKSPACE_API_REQUEST_LIMIT_PER_MINUTE),
                    ((client, "api_total"), _CLIENT_API_REQUEST_LIMIT_PER_MINUTE),
                ]
            )
            updated_buckets = []
            for bucket_key, limit in buckets:
                hits = [stamp for stamp in _request_buckets.get(bucket_key, []) if now - stamp < 60]
                if len(hits) >= limit:
                    return JSONResponse(status_code=429, headers={"Retry-After": "60"}, content={"detail": "请求较多，请稍后再试。"})
                hits.append(now)
                updated_buckets.append((bucket_key, hits))
            for bucket_key, hits in updated_buckets:
                _request_buckets[bucket_key] = hits
    response = await call_next(request)
    if request.state.workspace_id and 'refreshed_cookie' in locals() and refreshed_cookie:
        response.set_cookie(COOKIE_NAME, request.cookies.get(COOKIE_NAME, ""), max_age=retention_days() * 86400,
                            httponly=True, secure=safe_cookie(), samesite="lax", path="/")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response


@app.exception_handler(OperationalError)
def database_operational_error(_request, exc: OperationalError):
    if "locked" in str(exc).lower() or "busy" in str(exc).lower():
        return JSONResponse(status_code=503, headers={"Retry-After": "1"},
                            content={"detail": "本地数据库暂时繁忙，请稍后重试。"})
    return JSONResponse(status_code=503, content={"detail": "本地数据库暂时不可用。"})


@app.exception_handler(SQLAlchemyError)
def database_error(_request, _exc: SQLAlchemyError):
    return JSONResponse(status_code=503, content={"detail": "本地数据库暂时不可用。"})


class SequenceRequest(BaseModel):
    sequence: str = Field(min_length=1, max_length=100_000)
    kind: str = Field(default="sequence_stats", pattern="^(sequence_stats|vienna_mfe|pwm_scan|snv_analysis)$")
    pwm: list[dict[str, float]] | None = None
    pwms: list[dict[str, object]] | None = None
    snv_position: int | None = Field(default=None, ge=1)
    snv_ref: str | None = None
    snv_alt: str | None = None
    parameters: dict[str, object] = Field(default_factory=dict)


class ProjectRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)


class SampleRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class SequenceUpload(BaseModel):
    fasta: str = Field(min_length=1, max_length=1_000_000)


class TaskRequest(BaseModel):
    kind: str = Field(pattern="^(sequence_stats|vienna_mfe|pwm_scan|snv_analysis)$")
    sequence_version_id: str | None = None
    sequence: str | None = Field(default=None, max_length=100_000)
    pwm: list[dict[str, float]] | None = None
    pwms: list[dict[str, object]] | None = None
    reference_motif_id: str | None = Field(default=None, min_length=1, max_length=128)
    snv_position: int | None = Field(default=None, ge=1)
    snv_ref: str | None = None
    snv_alt: str | None = None
    parameters: dict[str, object] = Field(default_factory=dict)


class StructureMappingTaskRequest(BaseModel):
    sequence_version_id: str
    structure_asset_id: str


class StructureMappingSelectionRequest(BaseModel):
    candidate_key: str = Field(min_length=20, max_length=64)
    confirm_selection: bool = False


class SampleEvidenceLinkRequest(BaseModel):
    species: str = Field(min_length=1, max_length=128)
    basis: str = Field(pattern="^(gene_id|transcript_id|genomic_interval)$")
    gene_id: str | None = Field(default=None, max_length=128)
    transcript_id: str | None = Field(default=None, max_length=128)
    assembly: str | None = Field(default=None, max_length=64)
    chromosome: str | None = Field(default=None, max_length=64)
    start: int | None = Field(default=None, ge=0)
    end: int | None = Field(default=None, gt=0)
    strand: str | None = Field(default=None, pattern="^(\\+|-)$")
    identifier_source: str = Field(min_length=1, max_length=500)


class ReportRequest(BaseModel):
    task_id: str = Field(min_length=36, max_length=36)


@lru_cache(maxsize=1)
def database_engine():
    return make_engine()


@lru_cache(maxsize=1)
def task_queue() -> SQLiteTaskQueue:
    return SQLiteTaskQueue(database_engine())


def _not_found():
    raise HTTPException(status_code=404, detail="未找到该资源。")


def _owned_project(session, project_id: str, workspace_id: str) -> Project:
    item = session.scalar(select(Project).where(Project.project_id == project_id, Project.workspace_id == workspace_id))
    if not item: _not_found()
    return item


def _owned_sample(session, sample_id: str, workspace_id: str) -> RNASample:
    item = session.scalar(select(RNASample).join(Project, RNASample.project_id == Project.project_id).where(
        RNASample.sample_id == sample_id, Project.workspace_id == workspace_id))
    if not item: _not_found()
    return item


def _owned_sequence(session, sequence_id: str, workspace_id: str) -> SequenceVersion:
    item = session.scalar(select(SequenceVersion).join(RNASample, SequenceVersion.sample_id == RNASample.sample_id)
                          .join(Project, RNASample.project_id == Project.project_id).where(
                              SequenceVersion.sequence_version_id == sequence_id, Project.workspace_id == workspace_id))
    if not item: _not_found()
    return item


def _owned_task(session, task_id: str, workspace_id: str) -> AnalysisTask:
    item = session.scalar(select(AnalysisTask).where(AnalysisTask.task_id == task_id,
                                                    AnalysisTask.workspace_id == workspace_id))
    if not item: _not_found()
    return item


def _owned_artifact(session, artifact_id: str, workspace_id: str) -> Artifact:
    item = session.scalar(select(Artifact).where(Artifact.artifact_id == artifact_id,
                                                Artifact.workspace_id == workspace_id))
    if not item: _not_found()
    return item


@app.get("/api/v1/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "riboreg-api", "database": "sqlite"}


@app.get("/api/v1/visitor/session")
def visitor_session(request: Request, response: Response) -> dict[str, object]:
    raw = request.cookies.get(COOKIE_NAME, "")
    now = __import__("datetime").datetime.utcnow()
    with transaction(session_factory(database_engine())) as session:
        workspace = session.scalar(select(Workspace).where(Workspace.token_hash == digest(raw))) if raw else None
        recreated = bool(raw and (not workspace or workspace.is_legacy or workspace.expires_at <= now))
        if not workspace or workspace.is_legacy or workspace.expires_at <= now:
            workspace, raw, csrf = issue_workspace(session)
            logger.info("guest_workspace_created workspace_id=%s", workspace.workspace_id)
        else:
            csrf = workspace.csrf_token
            if not csrf:
                # Repair an incomplete legacy row before exposing a session.
                csrf = secrets.token_urlsafe(32)
                workspace.csrf_token = csrf
                workspace.csrf_hash = digest(csrf)
            workspace.last_seen_at = now
            workspace.expires_at = now + __import__("datetime").timedelta(days=retention_days())
        response.set_cookie(COOKIE_NAME, raw, max_age=retention_days() * 86400,
                            httponly=True, secure=safe_cookie(), samesite="lax", path="/")
        storage_used = session.scalar(select(func.coalesce(func.sum(Artifact.size_bytes), 0)).where(
            Artifact.workspace_id == workspace.workspace_id)) or 0
        result = {"workspace_id": workspace.workspace_id, "csrf_token": csrf,
                  "created_at": _iso_utc(workspace.created_at), "expires_at": _iso_utc(workspace.expires_at),
                  "retention_days": retention_days(), "recreated": recreated,
                  "storage_used_bytes": storage_used, "storage_limit_bytes": workspace_storage_bytes(),
                  "max_file_bytes": max_file_bytes()}
    return result


@app.get("/api/v1/visitor/export")
def visitor_export(request: Request) -> dict[str, object]:
    workspace_id = current_workspace_id(request)
    with session_factory(database_engine())() as session:
        projects = session.scalars(select(Project).where(Project.workspace_id == workspace_id)
                                   .order_by(Project.created_at)).all()
        samples = session.scalars(select(RNASample).join(Project).where(Project.workspace_id == workspace_id)
                                  .order_by(RNASample.created_at)).all()
        sample_ids = [item.sample_id for item in samples]
        sequences = session.scalars(select(SequenceVersion).where(SequenceVersion.sample_id.in_(sample_ids))).all() if sample_ids else []
        tasks = session.scalars(select(AnalysisTask).where(AnalysisTask.workspace_id == workspace_id)
                                .order_by(AnalysisTask.created_at)).all()
        task_ids = [item.task_id for item in tasks]
        results = session.scalars(select(AnalysisResult).join(AnalysisTask).where(
            AnalysisTask.workspace_id == workspace_id)).all() if task_ids else []
        artifacts = session.scalars(select(Artifact).where(Artifact.workspace_id == workspace_id)
                                    .order_by(Artifact.created_at)).all()
        return {
            "exported_at": _iso_utc(datetime.now(timezone.utc)),
            "workspace_id": workspace_id,
            "projects": [{"project_id": item.project_id, "name": item.name, "description": item.description,
                          "created_at": _iso_utc(item.created_at)} for item in projects],
            "samples": [{"sample_id": item.sample_id, "project_id": item.project_id, "name": item.name,
                         "created_at": _iso_utc(item.created_at)} for item in samples],
            "sequences": [{"sequence_version_id": item.sequence_version_id, "sample_id": item.sample_id,
                           "version": item.version, "original_sequence": item.original_sequence,
                           "normalized_sequence": item.normalized_sequence, "input_hash": item.input_hash,
                           "created_at": _iso_utc(item.created_at)} for item in sequences],
            "tasks": [{"task_id": item.task_id, "kind": item.payload.get("kind"), "status": item.status,
                       "payload": item.payload, "error_code": item.error_code,
                       "error_message": item.error_message,
                       "created_at": _iso_utc(item.created_at)} for item in tasks],
            "results": [{"result_id": item.result_id, "task_id": item.task_id,
                         "result": item.result_json, "created_at": _iso_utc(item.created_at)} for item in results],
            "artifacts": [{"artifact_id": item.artifact_id, "filename": item.original_name,
                           "size_bytes": item.size_bytes, "sha256": item.sha256,
                           "download_url": f"/api/v1/artifacts/{item.artifact_id}",
                           "created_at": _iso_utc(item.created_at)} for item in artifacts],
        }


@app.get("/api/v1/rbp/datasets")
def rbp_dataset_list() -> list[dict[str, object]]:
    with session_factory(database_engine())() as session:
        items = session.scalars(select(EvidenceDataset).order_by(EvidenceDataset.source, EvidenceDataset.accession)).all()
        return [{"accession": item.accession, "name": item.name, "source": item.source,
                 "source_url": item.source_url, "species": item.species, "assembly": item.genome_assembly,
                 "assay": item.metadata_json.get("assay"), "state": item.import_state,
                 "records": item.import_record_count, "license": item.license_info,
                 "sha256": item.sha256,
                 "downloaded_at": _iso_utc(item.downloaded_at)}
                for item in items]


@app.get("/api/v1/reference-motifs")
def reference_motif_list() -> list[dict[str, object]]:
    with session_factory(database_engine())() as session:
        items = session.scalars(select(ReferenceMotif).order_by(ReferenceMotif.source_database, ReferenceMotif.motif_id)).all()
        return [motif_metadata(item) for item in items]


@app.post("/api/v1/reference-motifs/cisbp-rna/M00087_2.00/import", status_code=201)
def reference_motif_import() -> dict[str, object]:
    try:
        with transaction(session_factory(database_engine())) as session:
            motif, created = import_srsf9_reference_motif(session)
            result = motif_metadata(motif)
            result["created"] = created
            return result
    except FileNotFoundError as exc:
        raise HTTPException(status_code=409, detail="未找到本地 CISBP-RNA 原始矩阵；请按项目文档从官方 URL 获取。") from exc
    except (UnicodeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/v1/rbp/datasets/ENCFF613UUR/import", status_code=202)
def rbp_encode_dataset_import() -> dict[str, str]:
    # Data acquisition is explicit and uses a fixed public ENCODE accession; private user
    # sequence and structure data are never part of this request.
    key = "public-rbp/ENCFF613UUR.bed.gz"
    try:
        LocalFilesystemStorage().get(key)
        LocalFilesystemStorage().get("public-rbp/ENCFF613UUR.manifest.json")
    except FileNotFoundError as exc:
        raise HTTPException(status_code=409, detail="尚未获取公开数据文件。请先运行 scripts/fetch_encode_eclip.py。") from exc
    return {"task_id": task_queue().enqueue({"kind": "rbp_evidence_import", "storage_key": key,
            "manifest_key": "public-rbp/ENCFF613UUR.manifest.json", "source_accession": "ENCFF613UUR"},
            f"rbp-import-ENCFF613UUR-{uuid4()}"), "status": "Queued"}


@app.get("/api/v1/rbp/evidence")
def rbp_evidence_search(query: str | None = None, species: str | None = None,
                        assay: str | None = None, cell_type: str | None = None,
                        dataset: str | None = None, gene_id: str | None = None,
                        transcript_id: str | None = None, assembly: str | None = None,
                        chromosome: str | None = None, start: int | None = None,
                        end: int | None = None, strand: str | None = None, page: int = Query(default=1, ge=1),
                        page_size: int = Query(default=25, ge=1, le=100),
                        sort: str = "coordinate") -> dict[str, object]:
    try:
        with session_factory(database_engine())() as session:
            return search_evidence(session, query=query, species=species, assay=assay,
                cell_type=cell_type, dataset=dataset, gene_id=gene_id, transcript_id=transcript_id,
                assembly=assembly, chromosome=chromosome, start=start, end=end, strand=strand,
                page=page, page_size=page_size, sort=sort)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/rbp/evidence/{evidence_id}")
def rbp_evidence_get(evidence_id: str) -> dict[str, object]:
    with session_factory(database_engine())() as session:
        item = evidence_detail(session, evidence_id)
        if item is None: raise HTTPException(status_code=404, detail="未找到该实验记录。")
        return item


@app.post("/api/v1/rbp/samples/{sample_id}/links", status_code=201)
def rbp_sample_link_create(sample_id: str, payload: SampleEvidenceLinkRequest, request: Request) -> dict[str, object]:
    try:
        with transaction(session_factory(database_engine())) as session:
            _owned_sample(session, sample_id, current_workspace_id(request))
            return associate_sample(session, sample_id=sample_id, **payload.model_dump())
    except LookupError as exc: raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc: raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/rbp/samples/{sample_id}/links")
def rbp_sample_links(sample_id: str, request: Request) -> list[dict[str, object]]:
    with session_factory(database_engine())() as session:
        _owned_sample(session, sample_id, current_workspace_id(request))
        links = session.scalars(select(SampleEvidenceLink).where(SampleEvidenceLink.sample_id == sample_id)
                                .order_by(SampleEvidenceLink.created_at.desc())).all()
        return [{"link_id": link.link_id, "sample_id": link.sample_id, "species": link.species,
                 "basis": link.basis, "gene_id": link.gene_id, "transcript_id": link.transcript_id,
                 "assembly": link.assembly, "chromosome": link.chromosome, "start": link.start, "end": link.end,
                 "strand": link.strand, "identifier_source": link.identifier_source,
                 "uncertainty": link.uncertainty} for link in links]


@app.get("/api/v1/rbp/samples/{sample_id}/evidence")
def rbp_sample_evidence(request: Request, sample_id: str, link_id: str | None = None,
                        page: int = Query(default=1, ge=1),
                        page_size: int = Query(default=25, ge=1, le=100)) -> dict[str, object]:
    with session_factory(database_engine())() as session:
        _owned_sample(session, sample_id, current_workspace_id(request))
        link = session.get(SampleEvidenceLink, link_id) if link_id else session.scalar(
            select(SampleEvidenceLink).where(SampleEvidenceLink.sample_id == sample_id)
            .order_by(SampleEvidenceLink.created_at.desc()))
        if not link or link.sample_id != sample_id:
            raise HTTPException(status_code=409, detail="请先为样本提供 Gene ID、Transcript ID 或兼容坐标关联。")
        return search_for_sample(session, link, page=page, page_size=page_size)


@app.post("/api/v1/analysis/sequence")
def sequence_analysis(payload: SequenceRequest) -> dict[str, object]:
    try:
        if payload.kind == "snv_analysis" and (payload.snv_position is None or payload.snv_ref is None or payload.snv_alt is None):
            raise ValueError("SNV 分析必须提供 1-based 突变位置、REF 和 ALT。")
        data: dict[str, object] = {"kind": payload.kind, "sequence": payload.sequence,
                                   "parameters": payload.parameters}
        if payload.pwm is not None:
            data["pwm"] = payload.pwm
        if payload.pwms is not None:
            data["pwms"] = payload.pwms
        if payload.kind == "snv_analysis":
            data["snv"] = {"position": payload.snv_position, "ref": payload.snv_ref, "alt": payload.snv_alt}
            data["parameters"] = {**payload.parameters, "snv": data["snv"]}
        return run_analysis(data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/v1/projects", status_code=201)
def project_create(payload: ProjectRequest, request: Request) -> dict[str, object]:
    workspace_id = current_workspace_id(request)
    sessions = session_factory(database_engine())
    with transaction(sessions) as session:
        count = session.scalar(select(func.count()).select_from(Project).where(Project.workspace_id == workspace_id)) or 0
        if count >= max_projects(): raise HTTPException(status_code=429, detail=f"每个访客最多创建 {max_projects()} 个项目。")
        item = create_project(session, payload.name, payload.description)
        item.workspace_id = workspace_id
        result = {"project_id": item.project_id, "name": item.name, "description": item.description,
                  "created_at": _iso_utc(item.created_at)}
    return result


@app.get("/api/v1/projects")
def project_list(request: Request) -> list[dict[str, object]]:
    with session_factory(database_engine())() as session:
        items = session.scalars(select(Project).where(Project.workspace_id == current_workspace_id(request))
                                .order_by(Project.created_at.desc())).all()
        return [{"project_id": p.project_id, "name": p.name, "description": p.description,
                 "created_at": _iso_utc(p.created_at)} for p in items]


@app.post("/api/v1/projects/{project_id}/samples", status_code=201)
def sample_create(project_id: str, payload: SampleRequest, request: Request) -> dict[str, str]:
    try:
        with transaction(session_factory(database_engine())) as session:
            _owned_project(session, project_id, current_workspace_id(request))
            sample = create_sample(session, project_id, payload.name)
            result = {"sample_id": sample.sample_id, "project_id": project_id, "name": sample.name}
            return result
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/v1/projects/{project_id}/samples")
def sample_list(project_id: str, request: Request) -> list[dict[str, str]]:
    with session_factory(database_engine())() as session:
        _owned_project(session, project_id, current_workspace_id(request))
        return [{"sample_id": x.sample_id, "project_id": x.project_id, "name": x.name}
                for x in list_samples(session, project_id)]


@app.post("/api/v1/samples/{sample_id}/sequences", status_code=201)
def sequence_save(sample_id: str, payload: SequenceUpload, request: Request) -> list[dict[str, object]]:
    try:
        with transaction(session_factory(database_engine())) as session:
            _owned_sample(session, sample_id, current_workspace_id(request))
            return save_fasta(session, sample_id, payload.fasta)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/samples/{sample_id}/sequences")
def sequence_list(sample_id: str, request: Request) -> list[dict[str, object]]:
    with session_factory(database_engine())() as session:
        _owned_sample(session, sample_id, current_workspace_id(request))
        return [{"sequence_version_id": x.sequence_version_id, "version": x.version,
                 "original_sequence": x.original_sequence, "normalized_sequence": x.normalized_sequence,
                 "input_hash": x.input_hash, "normalization": x.normalization,
                 "created_at": _iso_utc(x.created_at)} for x in list_sequences(session, sample_id)]


@app.post("/api/v1/samples/{sample_id}/structures", status_code=201)
async def structure_upload(sample_id: str, request: Request,
                           filename: str = Header(alias="X-Filename", min_length=1, max_length=255),
                           source_name: str | None = None, accession: str | None = None) -> dict[str, object]:
    workspace_id = current_workspace_id(request)
    declared = request.headers.get("content-length")
    if declared and int(declared) > max_file_bytes():
        raise HTTPException(status_code=413, detail="结构文件超过当前单文件上限。")
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > max_file_bytes():
            raise HTTPException(status_code=413, detail="结构文件超过当前单文件上限。")
        chunks.append(chunk)
    data = b"".join(chunks)
    suffix = Path(unquote(filename)).suffix.lower()
    prefix = data.lstrip()[:1024 * 1024]
    pdb_records = [line[:6].strip() for line in prefix.splitlines() if line.strip()]
    valid_content = (suffix in {".pdb", ".ent"} and any(record in {b"ATOM", b"HETATM"} for record in pdb_records)) or (
        suffix in {".cif", ".mmcif"} and b"_atom_site." in data.lower()
    )
    if not valid_content:
        raise HTTPException(status_code=422, detail="文件扩展名与 PDB/mmCIF 内容不匹配，或文件不是可识别的结构文本。")
    try:
        with immediate_transaction(session_factory(database_engine())) as session:
            _owned_sample(session, sample_id, workspace_id)
            used = session.scalar(select(func.coalesce(func.sum(Artifact.size_bytes), 0)).where(Artifact.workspace_id == workspace_id)) or 0
            if used + len(data) > workspace_storage_bytes():
                raise HTTPException(status_code=413, detail="工作空间文件存储已达到上限。")
            return save_structure_asset(session, sample_id, unquote(filename), data, source_name, accession, workspace_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/samples/{sample_id}/structures")
def structure_list(sample_id: str, request: Request) -> list[dict[str, object]]:
    with session_factory(database_engine())() as session:
        _owned_sample(session, sample_id, current_workspace_id(request))
        return list_structure_assets(session, sample_id)


@app.post("/api/v1/structure-mapping-tasks", status_code=202)
def structure_mapping_task_create(
    payload: StructureMappingTaskRequest,
    request: Request,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=128),
) -> dict[str, str]:
    with session_factory(database_engine())() as session:
        workspace_id = current_workspace_id(request)
        sequence_version = _owned_sequence(session, payload.sequence_version_id, workspace_id)
        sample = session.get(RNASample, sequence_version.sample_id)
        asset = session.get(StructureAsset, payload.structure_asset_id)
        if not asset or asset.sample_id != sequence_version.sample_id:
            raise HTTPException(status_code=404, detail="该 RNA 样本下找不到结构文件。")
        artifact = session.get(Artifact, asset.artifact_id)
        if not artifact or artifact.workspace_id != workspace_id: _not_found()
        source = session.get(DataSourceRecord, asset.source_id) if asset.source_id else None
        if not artifact:
            raise HTTPException(status_code=409, detail="结构文件元数据不存在。")
        structure_meta = {
            "structure_asset_id": asset.structure_asset_id,
            "artifact_id": artifact.artifact_id,
            "storage_key": artifact.storage_key,
            "sha256": artifact.sha256,
            "format": asset.format,
            "source_id": source.source_id if source else None,
            "source_name": source.name if source else "未记录来源",
            "accession": asset.structure_id,
            "claimed_accession": (source.metadata_json or {}).get("claimed_accession") if source else None,
            "source_verified": bool((source.metadata_json or {}).get("source_verified")) if source else False,
        }
        sequence_source_id = sequence_version.source_id
        sample_id = sample.sample_id
        project_id = sample.project_id
        sequence = sequence_version.normalized_sequence
        sequence_id = sequence_version.sequence_version_id
    content: dict[str, object] = {
        "kind": "structure_mapping",
        "sequence": sequence,
        "sequence_version_id": sequence_id,
        "_sequence_source_id": sequence_source_id,
        "_structure_meta": structure_meta,
        "_source_id": structure_meta["source_id"],
        "parameters": {"mode": "local", "match_score": 2, "mismatch_score": -2,
                       "gap_open_score": -6, "gap_extend_score": -1,
                       "minimum_identity": 0.5, "minimum_aligned_pairs": min(6, len(sequence))},
    }
    scoped_key = hashlib.sha256(f"{workspace_id}:{idempotency_key}".encode()).hexdigest()
    try:
        task_id = task_queue().enqueue(content, scoped_key, project_id=project_id,
                                   sample_id=sample_id, sequence_version_id=sequence_id, workspace_id=workspace_id)
    except ValueError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    return {"task_id": task_id, "status": "Queued"}


@app.post("/api/v1/tasks", status_code=202)
def create_task(payload: TaskRequest, request: Request,
                idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=128)) -> dict[str, str]:
    workspace_id = current_workspace_id(request)
    if payload.kind == "snv_analysis":
        if not payload.sequence_version_id:
            raise HTTPException(status_code=422, detail="SNV 分析必须选择一条已保存的 RNA 序列版本。")
        if payload.snv_position is None or payload.snv_ref is None or payload.snv_alt is None:
            raise HTTPException(status_code=422, detail="SNV 分析必须提供 1-based 突变位置、REF 和 ALT。")
    if payload.reference_motif_id and payload.kind != "snv_analysis":
        raise HTTPException(status_code=422, detail="参考 Motif 仅可用于 SNV WT/Mut 分析。")
    if payload.pwm is not None and payload.pwms is not None:
        raise HTTPException(status_code=422, detail="pwm 与 pwms 不能同时提供。")
    reference_spec: dict[str, object] | None = None
    if payload.reference_motif_id:
        with session_factory(database_engine())() as session:
            motif = session.get(ReferenceMotif, payload.reference_motif_id)
            if not motif:
                raise HTTPException(status_code=409, detail="所选参考 Motif 尚未导入本地数据库。")
            imported_at = motif.imported_at
            if imported_at.tzinfo is None:
                from datetime import timezone
                imported_at = imported_at.replace(tzinfo=timezone.utc)
            reference_spec = {
                "motif_id": motif.motif_id, "name": motif.motif_name, "matrix": motif.matrix,
                "source_metadata": {
                    "database": motif.source_database, "database_version": motif.source_version,
                    "organism": motif.species, "rbp": motif.rbp_name, "tf_id": motif.tf_id,
                    "motif_id": motif.motif_id, "assay_type": "RNAcompete", "study": motif.study,
                    "evidence_type": motif.evidence_type, "matrix_type": motif.matrix_type,
                    "base_order": motif.base_order, "sequence_length": motif.sequence_length,
                    "sha256": motif.sha256, "imported_at": _iso_utc(imported_at),
                    "url": motif.record_url, "source_url": motif.source_url,
                },
            }
    content: dict[str, object] = {"parameters": dict(payload.parameters)}
    project_id = sample_id = sequence_id = None
    sequence = payload.sequence
    if payload.sequence_version_id:
        with session_factory(database_engine())() as session:
            version = _owned_sequence(session, payload.sequence_version_id, workspace_id)
            sample = session.get(RNASample, version.sample_id)
            sequence = version.normalized_sequence
            content["_source_id"] = version.source_id
            sequence_id, sample_id, project_id = version.sequence_version_id, version.sample_id, sample.project_id
    if not sequence:
        raise HTTPException(status_code=422, detail="必须提供序列或已保存的序列版本。")
    if payload.kind == "snv_analysis":
        from riboreg_bioengine.snv import apply_snv
        try:
            apply_snv(sequence, int(payload.snv_position), str(payload.snv_ref), str(payload.snv_alt))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    content.update({"kind": payload.kind, "sequence": sequence})
    if payload.kind == "snv_analysis":
        variant = {"position": payload.snv_position, "ref": payload.snv_ref, "alt": payload.snv_alt}
        content["snv"] = variant
        content["parameters"]["snv"] = variant
        content["sequence_version_id"] = sequence_id
    if reference_spec:
        user_specs: list[dict[str, object]] = []
        if payload.pwms is not None:
            user_specs = [{key: spec[key] for key in ("motif_id", "name", "matrix") if key in spec}
                          for spec in payload.pwms]
        elif payload.pwm is not None:
            user_specs = [{"motif_id": str(payload.parameters.get("motif_id", "user_pwm_1")),
                           "name": str(payload.parameters.get("motif_name", "用户 PWM")), "matrix": payload.pwm}]
        content["pwms"] = [reference_spec, *user_specs]
    elif payload.pwm is not None:
        content["pwm"] = payload.pwm
    elif payload.pwms is not None:
        content["pwms"] = [{key: spec[key] for key in ("motif_id", "name", "matrix") if key in spec}
                           for spec in payload.pwms]
    scoped_key = hashlib.sha256(f"{workspace_id}:{idempotency_key}".encode()).hexdigest()
    try:
        task_id = task_queue().enqueue(content, scoped_key, project_id=project_id,
                                       sample_id=sample_id, sequence_version_id=sequence_id,
                                       workspace_id=workspace_id)
    except ValueError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="SQLite task service unavailable.") from exc
    return {"task_id": task_id, "status": "Queued"}


@app.get("/api/v1/tasks/{task_id}")
def task_get(task_id: str, request: Request) -> dict[str, object]:
    workspace_id = current_workspace_id(request)
    with session_factory(database_engine())() as session:
        _owned_task(session, task_id, workspace_id)
    task = task_queue().get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="分析任务不存在。")
    with session_factory(database_engine())() as session:
        item = session.get(AnalysisTask, task_id)
        if item:
            task["kind"] = item.payload.get("kind", "unknown")
            selection = session.get(StructureMappingSelection, task_id)
            if selection:
                task["mapping_selection"] = {
                    "candidate_key": selection.candidate_key,
                    "confirmed_by_user": selection.confirmed_by_user,
                    "mapping": selection.selection_json,
                }
    return task


@app.post("/api/v1/tasks/{task_id}/mapping-selection")
def structure_mapping_selection_save(task_id: str, payload: StructureMappingSelectionRequest, request: Request) -> dict[str, object]:
    try:
        with transaction(session_factory(database_engine())) as session:
            _owned_task(session, task_id, current_workspace_id(request))
            return persist_mapping_selection(session, task_id, payload.candidate_key,
                                             payload.confirm_selection)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/tasks")
def task_list(request: Request, project_id: str | None = None, sample_id: str | None = None) -> list[dict[str, object]]:
    with session_factory(database_engine())() as session:
        query = select(AnalysisTask, RNASample.name).outerjoin(
            RNASample, AnalysisTask.sample_id == RNASample.sample_id
        ).where(AnalysisTask.workspace_id == current_workspace_id(request)).order_by(AnalysisTask.created_at.desc())
        if project_id:
            query = query.where(AnalysisTask.project_id == project_id)
        if sample_id:
            query = query.where(AnalysisTask.sample_id == sample_id)
        rows = session.execute(query.limit(200)).all()
        return [{"task_id": task.task_id, "kind": task.payload.get("kind", "unknown"),
                 "status": task.status, "attempts": task.attempts, "error_code": task.error_code,
                 "error_message": task.error_message,
                 "project_id": task.project_id, "sample_id": task.sample_id, "sample_name": sample_name,
                 "sequence_version_id": task.sequence_version_id, "retry_of_task_id": task.retry_of_task_id,
                 "created_at": _iso_utc(task.created_at)}
                for task, sample_name in rows]


@app.post("/api/v1/tasks/{task_id}/cancel")
def task_cancel(task_id: str, request: Request) -> dict[str, str]:
    with session_factory(database_engine())() as session:
        _owned_task(session, task_id, current_workspace_id(request))
    result = task_queue().request_cancel(task_id)
    if result is None:
        raise HTTPException(status_code=404, detail="分析任务不存在。")
    return {"task_id": task_id, "status": result}


@app.post("/api/v1/tasks/{task_id}/retry", status_code=202)
def task_retry(task_id: str, request: Request) -> dict[str, str]:
    workspace_id = current_workspace_id(request)
    with session_factory(database_engine())() as session:
        original = _owned_task(session, task_id, workspace_id)
        if original.status != "Failed":
            raise HTTPException(status_code=409, detail="只有失败任务可以手动重试。")
        payload = dict(original.payload)
        project_id, sample_id, sequence_id = original.project_id, original.sample_id, original.sequence_version_id
    try:
        new_id = task_queue().enqueue(payload, hashlib.sha256(f"{workspace_id}:manual-retry-{uuid4()}".encode()).hexdigest(), project_id=project_id,
                                      sample_id=sample_id, sequence_version_id=sequence_id,
                                      retry_of_task_id=task_id, workspace_id=workspace_id)
    except ValueError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    return {"task_id": new_id, "retry_of_task_id": task_id, "status": "Queued"}


def _report_for_task(task_id: str, workspace_id: str) -> tuple[str, AnalysisTask]:
    with session_factory(database_engine())() as session:
        task_record = _owned_task(session, task_id, workspace_id)
    task_data = task_queue().get_task(task_id)
    if not task_data:
        raise HTTPException(status_code=404, detail="分析任务不存在。")
    if task_data.get("status") not in {"Succeeded", "Partial"} or not task_data.get("result"):
        raise HTTPException(status_code=409, detail="仅可为已完成且有持久化结果的任务生成报告。")
    with session_factory(database_engine())() as session:
        task = _owned_task(session, task_id, workspace_id)
        project = session.get(Project, task.project_id) if task.project_id else None
        sample = session.get(RNASample, task.sample_id) if task.sample_id else None
        sequence_version = session.get(SequenceVersion, task.sequence_version_id) if task.sequence_version_id else None
        content = build_analysis_report(task=task, result=task_data["result"],
            provenance=task_data.get("provenance"), project_name=project.name if project else None,
            sample_name=sample.name if sample else None, sequence_version=sequence_version)
        return content, task


@app.get("/api/v1/reports/preview")
def report_preview(request: Request, task_id: str = Query(min_length=36, max_length=36)) -> dict[str, object]:
    content, task = _report_for_task(task_id, current_workspace_id(request))
    return {"task_id": task_id, "project_id": task.project_id, "sample_id": task.sample_id, "content": content}


@app.post("/api/v1/reports", status_code=201)
def report_create(payload: ReportRequest, request: Request) -> dict[str, object]:
    workspace_id = current_workspace_id(request)
    content, task = _report_for_task(payload.task_id, workspace_id)
    filename = f"RiboReg-report-{task.task_id}-{uuid4().hex[:8]}.md"
    with transaction(session_factory(database_engine())) as session:
        item = store_artifact(session, content.encode("utf-8"), filename, task_id=task.task_id,
                              project_id=task.project_id, sample_id=task.sample_id, workspace_id=workspace_id)
        return {"report_id": item.artifact_id, "task_id": item.task_id, "project_id": item.project_id,
                "sample_id": item.sample_id, "filename": item.original_name, "sha256": item.sha256,
                "created_at": _iso_utc(item.created_at), "content": content}


@app.get("/api/v1/reports")
def report_list(request: Request, project_id: str | None = None) -> list[dict[str, object]]:
    with session_factory(database_engine())() as session:
        query = select(Artifact).where(Artifact.workspace_id == current_workspace_id(request),
                                      Artifact.original_name.like("RiboReg-report-%.md")).order_by(Artifact.created_at.desc())
        if project_id:
            query = query.where(Artifact.project_id == project_id)
        return [{"report_id": item.artifact_id, "task_id": item.task_id, "project_id": item.project_id,
                 "sample_id": item.sample_id, "filename": item.original_name,
                 "sha256": item.sha256, "created_at": _iso_utc(item.created_at)}
                for item in session.scalars(query.limit(200)).all()]


@app.get("/api/v1/reports/{report_id}")
def report_get(report_id: str, request: Request) -> dict[str, object]:
    import hashlib
    with session_factory(database_engine())() as session:
        item = session.scalar(select(Artifact).where(Artifact.artifact_id == report_id,
                                                    Artifact.workspace_id == current_workspace_id(request)))
        if not item or not item.original_name.startswith("RiboReg-report-") or not item.original_name.endswith(".md"):
            raise HTTPException(status_code=404, detail="分析报告不存在。")
        data = LocalFilesystemStorage().get(item.storage_key)
        if hashlib.sha256(data).hexdigest() != item.sha256:
            raise HTTPException(status_code=500, detail="报告文件完整性校验失败。")
        return {"report_id": item.artifact_id, "task_id": item.task_id, "project_id": item.project_id,
                "sample_id": item.sample_id, "filename": item.original_name, "sha256": item.sha256,
                "created_at": _iso_utc(item.created_at), "content": data.decode("utf-8")}


@app.post("/api/v1/artifacts", status_code=201)
async def artifact_upload(request: Request, filename: str = Header(alias="X-Filename", min_length=1, max_length=255),
                          project_id: str | None = None, sample_id: str | None = None,
                          task_id: str | None = None) -> dict[str, object]:
    workspace_id = current_workspace_id(request)
    declared = request.headers.get("content-length")
    if declared and int(declared) > max_file_bytes():
        raise HTTPException(status_code=413, detail="文件超过当前单文件上限。")
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > max_file_bytes():
            raise HTTPException(status_code=413, detail="文件超过当前单文件上限。")
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        raise HTTPException(status_code=413, detail="文件不能为空。")
    with immediate_transaction(session_factory(database_engine())) as session:
        if project_id: _owned_project(session, project_id, workspace_id)
        if sample_id:
            owned_sample = _owned_sample(session, sample_id, workspace_id)
            if project_id and owned_sample.project_id != project_id: _not_found()
            project_id = owned_sample.project_id
        if task_id:
            owned_task = _owned_task(session, task_id, workspace_id)
            if project_id and owned_task.project_id != project_id: _not_found()
            if sample_id and owned_task.sample_id != sample_id: _not_found()
            project_id, sample_id = owned_task.project_id, owned_task.sample_id
        used = session.scalar(select(func.coalesce(func.sum(Artifact.size_bytes), 0)).where(Artifact.workspace_id == workspace_id)) or 0
        if used + len(data) > workspace_storage_bytes():
            raise HTTPException(status_code=413, detail="工作空间文件存储已达到上限。")
        item = store_artifact(session, data, Path(unquote(filename)).name, task_id=task_id,
                              project_id=project_id, sample_id=sample_id, workspace_id=workspace_id)
        return {"artifact_id": item.artifact_id, "filename": item.original_name, "media_type": item.media_type,
                "size_bytes": item.size_bytes, "sha256": item.sha256}


@app.get("/api/v1/artifacts/{artifact_id}")
def artifact_download(artifact_id: str, request: Request) -> Response:
    with session_factory(database_engine())() as session:
        item = _owned_artifact(session, artifact_id, current_workspace_id(request))
        data = LocalFilesystemStorage().get(item.storage_key)
        import hashlib
        if hashlib.sha256(data).hexdigest() != item.sha256:
            raise HTTPException(status_code=500, detail="文件产物完整性校验失败。")
        return Response(content=data, media_type=item.media_type,
                        headers={"Content-Disposition": _attachment_content_disposition(item.original_name)})
