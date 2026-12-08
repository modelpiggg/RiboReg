from __future__ import annotations

import hashlib
from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.orm import Session
from riboreg_bioengine.sequence import analyze_rna, parse_fasta_records
from riboreg_platform_core.infrastructure.models import DataSourceRecord, Project, RNASample, SequenceVersion, utcnow


def create_project(session: Session, name: str, description: str | None = None) -> Project:
    item = Project(project_id=str(uuid4()), name=name.strip(), description=description)
    session.add(item)
    session.flush()
    return item


def list_projects(session: Session) -> list[Project]:
    return list(session.scalars(select(Project).order_by(Project.created_at.desc())).all())


def create_sample(session: Session, project_id: str, name: str) -> RNASample:
    if not session.get(Project, project_id):
        raise LookupError("项目不存在。")
    item = RNASample(sample_id=str(uuid4()), project_id=project_id, name=name.strip())
    session.add(item)
    session.flush()
    return item


def list_samples(session: Session, project_id: str) -> list[RNASample]:
    return list(session.scalars(select(RNASample).where(RNASample.project_id == project_id).order_by(RNASample.created_at)).all())


def save_fasta(session: Session, sample_id: str, fasta: str) -> list[dict[str, object]]:
    sample = session.get(RNASample, sample_id)
    if not sample:
        raise LookupError("样本不存在。")
    records = parse_fasta_records(fasta)
    source = DataSourceRecord(source_id=str(uuid4()), name="user-provided FASTA",
                              license="user-provided", metadata_json={"record_count": len(records)})
    session.add(source)
    session.flush()
    output = []
    for index, record in enumerate(records, start=1):
        raw = record["sequence"]
        analyzed = analyze_rna(raw)
        existing = session.scalar(select(SequenceVersion.version).where(SequenceVersion.sample_id == sample_id).order_by(SequenceVersion.version.desc()).limit(1))
        version = (existing or 0) + 1
        normalized = str(analyzed["sequence"])
        item = SequenceVersion(
            sequence_version_id=str(uuid4()), sample_id=sample_id, version=version,
            original_sequence=raw, normalized_sequence=normalized,
            input_hash=hashlib.sha256(normalized.encode("ascii")).hexdigest(),
            source_id=source.source_id,
            normalization={"operation": "strip_whitespace_uppercase", "header": record["header"]},
            created_at=utcnow(),
        )
        session.add(item)
        output.append({"sequence_version_id": item.sequence_version_id, "sample_id": sample_id,
                       "version": version, "header": record["header"], "original_sequence": raw,
                       "normalized_sequence": normalized, "input_hash": item.input_hash,
                       "analysis": analyzed})
    session.flush()
    return output


def list_sequences(session: Session, sample_id: str) -> list[SequenceVersion]:
    return list(session.scalars(select(SequenceVersion).where(SequenceVersion.sample_id == sample_id).order_by(SequenceVersion.version)).all())
