"""Idempotent persistence and read models for the locally verified reference motif."""
from __future__ import annotations

from datetime import timezone
from pathlib import Path
from sqlalchemy.orm import Session

from riboreg_bioengine.reference_motifs import load_srsf9_reference
from riboreg_platform_core.infrastructure.models import ReferenceMotif, utcnow


def import_srsf9_reference_motif(session: Session, path: Path | None = None) -> tuple[ReferenceMotif, bool]:
    data = load_srsf9_reference(path)
    motif = session.get(ReferenceMotif, str(data["motif_id"]))
    if motif:
        if motif.sha256 != data["sha256"]:
            raise ValueError("本地参考 Motif 与已保存版本校验值不同，拒绝静默覆盖。")
        return motif, False
    motif = ReferenceMotif(
        motif_id=str(data["motif_id"]), motif_name=str(data["motif_name"]), tf_id=str(data["tf_id"]),
        rbp_name=str(data["rbp_name"]), species=str(data["species"]),
        source_database=str(data["source_database"]), source_version=str(data["source_version"]),
        source_url=str(data["source_url"]), record_url=str(data["record_url"]), study=str(data["study"]),
        evidence_type=str(data["evidence_type"]), matrix=data["matrix"], matrix_type=str(data["matrix_type"]),
        base_order=data["base_order"], sequence_length=int(data["sequence_length"]),
        sha256=str(data["sha256"]), imported_at=utcnow(),
    )
    session.add(motif)
    session.flush()
    return motif, True


def motif_metadata(motif: ReferenceMotif) -> dict[str, object]:
    imported_at = motif.imported_at
    if imported_at.tzinfo is None:
        imported_at = imported_at.replace(tzinfo=timezone.utc)
    return {
        "motif_id": motif.motif_id, "motif_name": motif.motif_name, "tf_id": motif.tf_id,
        "rbp_name": motif.rbp_name, "species": motif.species, "source_database": motif.source_database,
        "source_version": motif.source_version, "source_url": motif.source_url, "record_url": motif.record_url,
        "study": motif.study, "evidence_type": motif.evidence_type, "matrix_type": motif.matrix_type,
        "base_order": motif.base_order, "sequence_length": motif.sequence_length, "sha256": motif.sha256,
        "imported_at": imported_at.isoformat(),
    }
