"""Persistent local domain records for the single-user SQLite deployment."""
from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    # SQLite stores naive timestamps; the application contract is UTC throughout.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Workspace(Base):
    __tablename__ = "workspaces"
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    csrf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    # The SQLite migration keeps this column nullable to avoid rebuilding the
    # referenced workspaces table. Application code always creates a token
    # and repairs a missing legacy token before issuing a visitor session.
    csrf_token: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_legacy: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class Project(Base):
    __tablename__ = "projects"
    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    workspace_id: Mapped[str | None] = mapped_column(ForeignKey("workspaces.workspace_id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    samples: Mapped[list["RNASample"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class RNASample(Base):
    __tablename__ = "rna_samples"
    sample_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    project: Mapped[Project] = relationship(back_populates="samples")
    sequences: Mapped[list["SequenceVersion"]] = relationship(back_populates="sample", cascade="all, delete-orphan")


class SequenceVersion(Base):
    __tablename__ = "sequence_versions"
    sequence_version_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    sample_id: Mapped[str] = mapped_column(ForeignKey("rna_samples.sample_id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    original_sequence: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_sequence: Mapped[str] = mapped_column(Text, nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("data_source_records.source_id", ondelete="SET NULL", name="fk_sequence_versions_source_id"))
    normalization: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    sample: Mapped[RNASample] = relationship(back_populates="sequences")
    __table_args__ = (UniqueConstraint("sample_id", "version", name="uq_sequence_sample_version"),)


class AnalysisTask(Base):
    __tablename__ = "analysis_tasks"
    task_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    workspace_id: Mapped[str | None] = mapped_column(ForeignKey("workspaces.workspace_id", ondelete="CASCADE"), index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.project_id", ondelete="SET NULL"), index=True)
    sample_id: Mapped[str | None] = mapped_column(ForeignKey("rna_samples.sample_id", ondelete="SET NULL"), index=True)
    sequence_version_id: Mapped[str | None] = mapped_column(ForeignKey("sequence_versions.sequence_version_id", ondelete="SET NULL"), index=True)
    retry_of_task_id: Mapped[str | None] = mapped_column(ForeignKey("analysis_tasks.task_id", ondelete="SET NULL"), index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    lease_owner: Mapped[str | None] = mapped_column(String(128))
    lease_token: Mapped[str | None] = mapped_column(String(36))
    lease_generation: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(96))
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    results: Mapped[list["AnalysisResult"]] = relationship(back_populates="task", cascade="all, delete-orphan")


class AlgorithmRecord(Base):
    __tablename__ = "algorithm_records"
    algorithm_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    tool_version: Mapped[str | None] = mapped_column(String(64))
    parameters_schema: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("name", "version", "tool_version", name="uq_algorithm_version"),)


class DataSourceRecord(Base):
    __tablename__ = "data_source_records"
    source_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    accession: Mapped[str | None] = mapped_column(String(200))
    source_url: Mapped[str | None] = mapped_column(Text)
    license: Mapped[str | None] = mapped_column(String(200))
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class AnalysisResult(Base):
    __tablename__ = "analysis_results"
    result_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("analysis_tasks.task_id", ondelete="CASCADE"), index=True)
    algorithm_id: Mapped[str | None] = mapped_column(ForeignKey("algorithm_records.algorithm_id", ondelete="SET NULL"))
    source_id: Mapped[str | None] = mapped_column(ForeignKey("data_source_records.source_id", ondelete="SET NULL"))
    generation: Mapped[int] = mapped_column(Integer, nullable=False)
    result_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    task: Mapped[AnalysisTask] = relationship(back_populates="results")
    __table_args__ = (UniqueConstraint("task_id", "generation", name="uq_result_task_generation"),)


class StructureAsset(Base):
    __tablename__ = "structure_assets"
    structure_asset_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    sample_id: Mapped[str | None] = mapped_column(ForeignKey("rna_samples.sample_id", ondelete="SET NULL"), index=True)
    artifact_id: Mapped[str] = mapped_column(ForeignKey("artifacts.artifact_id", ondelete="CASCADE"))
    structure_id: Mapped[str | None] = mapped_column(String(32))
    format: Mapped[str] = mapped_column(String(16), nullable=False)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("data_source_records.source_id", ondelete="SET NULL"))


class StructureMappingSelection(Base):
    __tablename__ = "structure_mapping_selections"
    task_id: Mapped[str] = mapped_column(ForeignKey("analysis_tasks.task_id", ondelete="CASCADE"), primary_key=True)
    candidate_key: Mapped[str] = mapped_column(String(64), nullable=False)
    confirmed_by_user: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    selection_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class RBPRecord(Base):
    __tablename__ = "rbp_records"
    rbp_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    gene_symbol: Mapped[str | None] = mapped_column(String(128), index=True)
    gene_id: Mapped[str | None] = mapped_column(String(128), index=True)
    uniprot_id: Mapped[str | None] = mapped_column(String(32), index=True)
    species: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    identifier_source: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("gene_symbol", "species", name="uq_rbp_symbol_species"),)


class EvidenceDataset(Base):
    __tablename__ = "evidence_datasets"
    dataset_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    accession: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    source: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str | None] = mapped_column(String(128))
    license_info: Mapped[str | None] = mapped_column(Text)
    species: Mapped[str | None] = mapped_column(String(128), index=True)
    genome_assembly: Mapped[str | None] = mapped_column(String(64), index=True)
    file_format: Mapped[str | None] = mapped_column(String(64))
    coordinate_system: Mapped[str | None] = mapped_column(String(64))
    source_checksum: Mapped[str | None] = mapped_column(String(128))
    sha256: Mapped[str | None] = mapped_column(String(64))
    original_filename: Mapped[str | None] = mapped_column(String(255))
    storage_key: Mapped[str | None] = mapped_column(Text)
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    imported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    import_state: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    import_record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    import_error: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class EvidenceExperiment(Base):
    __tablename__ = "evidence_experiments"
    experiment_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    accession: Mapped[str] = mapped_column(String(128), nullable=False)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("evidence_datasets.dataset_id", ondelete="CASCADE"), index=True)
    rbp_id: Mapped[str] = mapped_column(ForeignKey("rbp_records.rbp_id", ondelete="RESTRICT"), index=True)
    assay: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    species: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    cell_type: Mapped[str | None] = mapped_column(String(200), index=True)
    conditions: Mapped[str | None] = mapped_column(Text)
    replicate_info: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    __table_args__ = (UniqueConstraint("accession", "dataset_id", name="uq_experiment_accession_dataset"),)


class EvidenceReference(Base):
    __tablename__ = "evidence_references"
    reference_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("evidence_datasets.dataset_id", ondelete="CASCADE"), index=True)
    source_record_id: Mapped[str] = mapped_column(String(200), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    raw_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class BindingEvidence(Base):
    __tablename__ = "binding_evidence"
    evidence_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    rbp_id: Mapped[str] = mapped_column(ForeignKey("rbp_records.rbp_id", ondelete="RESTRICT"), index=True)
    experiment_id: Mapped[str] = mapped_column(ForeignKey("evidence_experiments.experiment_id", ondelete="CASCADE"), index=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("evidence_datasets.dataset_id", ondelete="CASCADE"), index=True)
    reference_id: Mapped[str] = mapped_column(ForeignKey("evidence_references.reference_id", ondelete="CASCADE"), index=True)
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    gene_id: Mapped[str | None] = mapped_column(String(128), index=True)
    transcript_id: Mapped[str | None] = mapped_column(String(128), index=True)
    genome_assembly: Mapped[str | None] = mapped_column(String(64), index=True)
    chromosome: Mapped[str | None] = mapped_column(String(64), index=True)
    start: Mapped[int | None] = mapped_column(Integer)
    end: Mapped[int | None] = mapped_column(Integer)
    strand: Mapped[str | None] = mapped_column(String(1))
    coordinate_system: Mapped[str | None] = mapped_column(String(64))
    raw_score: Mapped[str | None] = mapped_column(String(128))
    score_type: Mapped[str | None] = mapped_column(String(160))
    source_record_id: Mapped[str] = mapped_column(String(200), nullable=False)
    raw_fields: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    __table_args__ = (
        UniqueConstraint("dataset_id", "source_record_id", name="uq_evidence_dataset_record"),
        Index("ix_evidence_region", "genome_assembly", "chromosome", "start", "end"),
    )


class ReferenceMotif(Base):
    """A source-traceable reference sequence motif, separate from experiment evidence."""
    __tablename__ = "reference_motifs"
    motif_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    motif_name: Mapped[str] = mapped_column(String(200), nullable=False)
    tf_id: Mapped[str] = mapped_column(String(128), nullable=False)
    rbp_name: Mapped[str] = mapped_column(String(200), nullable=False)
    species: Mapped[str] = mapped_column(String(128), nullable=False)
    source_database: Mapped[str] = mapped_column(String(128), nullable=False)
    source_version: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    record_url: Mapped[str] = mapped_column(Text, nullable=False)
    study: Mapped[str] = mapped_column(String(256), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(32), nullable=False)
    matrix: Mapped[list[dict[str, float]]] = mapped_column(JSON, nullable=False)
    matrix_type: Mapped[str] = mapped_column(String(64), nullable=False)
    base_order: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    sequence_length: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SampleEvidenceLink(Base):
    __tablename__ = "sample_evidence_links"
    link_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    sample_id: Mapped[str] = mapped_column(ForeignKey("rna_samples.sample_id", ondelete="CASCADE"), index=True)
    species: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    basis: Mapped[str] = mapped_column(String(32), nullable=False)
    gene_id: Mapped[str | None] = mapped_column(String(128), index=True)
    transcript_id: Mapped[str | None] = mapped_column(String(128), index=True)
    assembly: Mapped[str | None] = mapped_column(String(64), index=True)
    chromosome: Mapped[str | None] = mapped_column(String(64))
    start: Mapped[int | None] = mapped_column(Integer)
    end: Mapped[int | None] = mapped_column(Integer)
    strand: Mapped[str | None] = mapped_column(String(1))
    coordinate_system: Mapped[str | None] = mapped_column(String(64))
    identifier_source: Mapped[str] = mapped_column(Text, nullable=False)
    uncertainty: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Artifact(Base):
    __tablename__ = "artifacts"
    artifact_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str | None] = mapped_column(ForeignKey("workspaces.workspace_id", ondelete="CASCADE"), index=True)
    storage_key: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    media_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("analysis_tasks.task_id", ondelete="SET NULL"), index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.project_id", ondelete="SET NULL"), index=True)
    sample_id: Mapped[str | None] = mapped_column(ForeignKey("rna_samples.sample_id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class StorageAdapter:
    """Storage contract; production implementation is local filesystem only in P0."""
    def put(self, key: str, data: bytes) -> None:
        raise NotImplementedError

    def get(self, key: str) -> bytes:
        raise NotImplementedError

    def delete(self, key: str) -> None:
        raise NotImplementedError


class LocalFilesystemStorage(StorageAdapter):
    def __init__(self, root=None):
        from pathlib import Path
        from riboreg_platform_core.infrastructure.database import database_path
        self.root = (Path(root) if root else database_path().parent / "artifacts").resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _target(self, key: str):
        from pathlib import Path
        candidate = (self.root / key).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise ValueError("storage key escapes local storage root")
        return candidate

    def put(self, key: str, data: bytes) -> None:
        import os
        import tempfile
        target = self._target(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".riboreg-", dir=target.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def get(self, key: str) -> bytes:
        return self._target(key).read_bytes()

    def delete(self, key: str) -> None:
        target = self._target(key)
        if target.exists():
            target.unlink()
