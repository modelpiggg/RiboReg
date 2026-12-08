"""Local structure-asset provenance and explicit mapping-choice persistence."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from riboreg_platform_core.infrastructure.models import (
    AnalysisResult, AnalysisTask, Artifact, DataSourceRecord, Project, RNASample,
    StructureAsset, StructureMappingSelection, utcnow,
)
from riboreg_platform_core.application.artifact_service import store_artifact


STRUCTURE_SUFFIXES = {".pdb": "pdb", ".ent": "pdb", ".cif": "mmcif", ".mmcif": "mmcif"}


def save_structure_asset(session: Session, sample_id: str, filename: str, content: bytes,
                         source_name: str | None = None, accession: str | None = None,
                         workspace_id: str | None = None) -> dict[str, Any]:
    suffix = Path(filename).suffix.lower()
    if suffix not in STRUCTURE_SUFFIXES:
        raise ValueError("结构文件仅支持 PDB、CIF 或 mmCIF。")
    if not content or len(content) > 25 * 1024 * 1024:
        raise ValueError("结构文件为空或超过 25 MiB 上限。")
    sample = session.get(RNASample, sample_id)
    if not sample:
        raise LookupError("样本不存在。")
    project = session.get(Project, sample.project_id)
    submitted_label = source_name.strip()[:200] if source_name and source_name.strip() else None
    accession_value = accession.upper().strip() if accession else None
    if accession_value and not re.fullmatch(r"[0-9][A-Z0-9]{3}", accession_value):
        raise ValueError("PDB accession 格式无效。")
    # Upload metadata is user-declared, not proof that the file came from RCSB.
    # A verified public fetch must use a separate acquisition path that records
    # the retrieval URL, time, checksum and applicable source terms.
    name = "用户提供文件（来源未核验）"
    source = DataSourceRecord(
        source_id=str(uuid4()), name=name, accession=None, source_url=None,
        license="user-provided; redistribution permissions not verified",
        retrieved_at=None, metadata_json={
            "kind": "structure_file", "format": STRUCTURE_SUFFIXES[suffix],
            "source_type": "user_provided", "source_provider": None,
            "submitted_label": submitted_label, "claimed_accession": accession_value,
            "source_verified": False,
        },
    )
    session.add(source)
    session.flush()
    artifact = store_artifact(session, content, filename, project_id=sample.project_id, sample_id=sample_id,
                              workspace_id=workspace_id)
    asset = StructureAsset(
        structure_asset_id=str(uuid4()), sample_id=sample_id, artifact_id=artifact.artifact_id,
        structure_id=None, format=STRUCTURE_SUFFIXES[suffix], source_id=source.source_id,
    )
    session.add(asset)
    session.flush()
    return {"structure_asset_id": asset.structure_asset_id, "artifact_id": artifact.artifact_id,
            "filename": artifact.original_name, "format": asset.format, "sha256": artifact.sha256,
            "size_bytes": artifact.size_bytes, "source_id": source.source_id, "source_name": source.name,
            "accession": None, "claimed_accession": accession_value,
            "source_verified": False}


def list_structure_assets(session: Session, sample_id: str) -> list[dict[str, Any]]:
    rows = session.execute(
        select(StructureAsset, Artifact, DataSourceRecord)
        .join(Artifact, StructureAsset.artifact_id == Artifact.artifact_id)
        .outerjoin(DataSourceRecord, StructureAsset.source_id == DataSourceRecord.source_id)
        .where(StructureAsset.sample_id == sample_id)
        .order_by(Artifact.created_at.desc())
    ).all()
    return [{"structure_asset_id": asset.structure_asset_id, "artifact_id": artifact.artifact_id,
             "filename": artifact.original_name, "format": asset.format, "sha256": artifact.sha256,
             "size_bytes": artifact.size_bytes, "source_id": source.source_id if source else None,
             "source_name": source.name if source else None, "accession": asset.structure_id,
             "claimed_accession": (source.metadata_json or {}).get("claimed_accession") if source else None,
             "source_verified": bool((source.metadata_json or {}).get("source_verified")) if source else False}
            for asset, artifact, source in rows]


def persist_mapping_selection(session: Session, task_id: str, candidate_key: str,
                              confirmed_by_user: bool) -> dict[str, Any]:
    task = session.get(AnalysisTask, task_id)
    if not task or task.payload.get("kind") != "structure_mapping":
        raise LookupError("结构映射任务不存在。")
    if task.status != "Succeeded":
        raise RuntimeError("只有已完成的结构映射任务可以选择候选链。")
    result_record = session.scalar(select(AnalysisResult).where(AnalysisResult.task_id == task_id)
                                    .order_by(AnalysisResult.created_at.desc()))
    result = result_record.result_json if result_record else None
    candidates = result.get("candidates", []) if isinstance(result, dict) else []
    candidate = next((item for item in candidates if item.get("candidate_key") == candidate_key), None)
    if not candidate:
        raise LookupError("该任务中没有此映射候选。")
    if candidate.get("requires_confirmation", candidate.get("match_type") != "exact") and not confirmed_by_user:
        raise ValueError("短序列、局部或近似匹配必须由用户明确确认后才能高亮。")
    selection = session.get(StructureMappingSelection, task_id)
    if selection is None:
        selection = StructureMappingSelection(
            task_id=task_id, candidate_key=candidate_key,
            confirmed_by_user=confirmed_by_user, selection_json=candidate,
            created_at=utcnow(),
        )
        session.add(selection)
    else:
        selection.candidate_key = candidate_key
        selection.confirmed_by_user = confirmed_by_user
        selection.selection_json = candidate
        selection.created_at = utcnow()
    session.flush()
    return {"task_id": task_id, "candidate_key": candidate_key,
            "confirmed_by_user": confirmed_by_user, "mapping": candidate}
