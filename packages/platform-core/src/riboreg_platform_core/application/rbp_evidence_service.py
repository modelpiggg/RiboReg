"""Persistence and query services for source-traceable experimental evidence."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from riboreg_bioengine.rbp_evidence import parse_narrowpeak
from riboreg_platform_core.infrastructure.models import (
    BindingEvidence, EvidenceDataset, EvidenceExperiment, EvidenceReference,
    RBPRecord, SampleEvidenceLink,
)


def import_encode_narrowpeak(session: Session, content: bytes, *, downloaded_at: datetime | None = None,
                             storage_key: str = "public-rbp/ENCFF613UUR.bed.gz") -> dict[str, object]:
    accession = "ENCFF613UUR"
    parsed = parse_narrowpeak(content, accession=accession)
    digest = hashlib.sha256(content).hexdigest()
    dataset = session.scalar(select(EvidenceDataset).where(EvidenceDataset.accession == accession))
    source_md5 = hashlib.md5(content, usedforsecurity=False).hexdigest()
    if source_md5 != "287106917170417a4ec373fd68daac02":
        raise ValueError("文件 MD5 与 ENCODE 官方发布的 ENCFF613UUR 校验值不一致。")
    if dataset is not None and dataset.sha256 == digest and dataset.import_state == "complete":
        return {"dataset_accession": accession, "experiment_accession": "ENCSR381VNR",
                "records_imported": dataset.import_record_count, "sha256": digest, "idempotent": True,
                "already_imported": True, "downloaded_at": dataset.downloaded_at.isoformat() if dataset.downloaded_at else None,
                "species": "Homo sapiens", "assembly": "GRCh38"}
    if dataset is None:
        dataset = EvidenceDataset(
            dataset_id=str(uuid4()), accession=accession, name="SRSF9 K562 eCLIP replicate 2 peaks",
            source="ENCODE", source_url=f"https://www.encodeproject.org/files/{accession}/",
            version="released-2022-01-12", license_info="Released ENCODE data: unrestricted use after release; cite ENCODE and producer",
            species="Homo sapiens", genome_assembly="GRCh38", file_format="bed narrowPeak",
            coordinate_system="BED 0-based half-open", source_checksum="287106917170417a4ec373fd68daac02",
            sha256=digest, original_filename=f"{accession}.bed.gz", imported_at=datetime.now(timezone.utc),
            storage_key=storage_key,
            downloaded_at=downloaded_at,
            import_state="importing", metadata_json={"status": "released", "assay": "eCLIP", "pipeline": "eCLIP pipeline v2",
                                                     "biosample": "K562", "biological_replicate": 2, "technical_replicate": "2_1",
                                                     "organism": "Homo sapiens", "target": "SRSF9", "file_size_reported": 260000,
                                                     "attribution": "Gene Yeo, UCSD; ENCODE4"},
        )
        session.add(dataset)
        session.flush()
    else:
        dataset.downloaded_at = downloaded_at or dataset.downloaded_at
        dataset.storage_key = storage_key
        if dataset.sha256 != digest:
            dataset.sha256 = digest
        dataset.import_state = "importing"
        session.query(BindingEvidence).filter(BindingEvidence.dataset_id == dataset.dataset_id).delete(synchronize_session=False)
        session.query(EvidenceReference).filter(EvidenceReference.dataset_id == dataset.dataset_id).delete(synchronize_session=False)

    rbp = session.scalar(select(RBPRecord).where(RBPRecord.gene_symbol == "SRSF9", RBPRecord.species == "Homo sapiens"))
    if rbp is None:
        rbp = RBPRecord(rbp_id=str(uuid4()), name="Serine/arginine-rich splicing factor 9", gene_symbol="SRSF9",
                        gene_id=None, uniprot_id=None, species="Homo sapiens", identifier_source="ENCODE target accession metadata")
        session.add(rbp)
        session.flush()
    experiment = session.scalar(select(EvidenceExperiment).where(
        EvidenceExperiment.accession == "ENCSR381VNR", EvidenceExperiment.dataset_id == dataset.dataset_id))
    if experiment is None:
        experiment = EvidenceExperiment(
            experiment_id=str(uuid4()), accession="ENCSR381VNR", dataset_id=dataset.dataset_id, rbp_id=rbp.rbp_id,
            assay="eCLIP", species="Homo sapiens", cell_type="K562", conditions=None,
            replicate_info={"biological_replicate": 2, "technical_replicate": "2_1", "replication_type": "isogenic"},
            source_url="https://www.encodeproject.org/experiments/ENCSR381VNR/",
        )
        session.add(experiment)
        session.flush()
    refs = {"source": "ENCODE", "file_accession": accession, "experiment_accession": "ENCSR381VNR",
            "source_url": dataset.source_url, "file_format": "bed narrowPeak", "assembly": "GRCh38",
            "coordinate_system": "0-based, half-open", "raw_fields": ["chrom", "start", "end", "name", "score", "strand", "signalValue", "pValue", "qValue", "peak"],
            "original_file_sha256": digest, "source_md5": dataset.source_checksum}
    ref = EvidenceReference(reference_id=str(uuid4()), dataset_id=dataset.dataset_id, source_record_id=accession,
                            source_url=dataset.source_url, raw_metadata=refs)
    session.add(ref)
    # BindingEvidence references the source row by FK. Flush it explicitly because
    # there is no ORM relationship ordering these two independently-added objects.
    session.flush()
    added = 0
    for record in parsed:
        session.add(BindingEvidence(
            evidence_id=str(uuid4()), rbp_id=rbp.rbp_id, experiment_id=experiment.experiment_id,
            dataset_id=dataset.dataset_id, reference_id=ref.reference_id, target_type="genomic_interval",
            gene_id=None, transcript_id=None, genome_assembly="GRCh38", chromosome=record.chrom,
            start=record.start, end=record.end, strand=record.strand, coordinate_system="BED 0-based half-open",
            raw_score=record.score, score_type="narrowPeak.score (0-1000; ENCODE file field)",
            source_record_id=record.record_id,
            raw_fields={"fields": list(record.raw_fields), "signal_value": record.signal_value,
                        "p_value": record.p_value, "q_value": record.q_value, "peak_offset": record.peak_offset},
        ))
        added += 1
    dataset.import_state = "complete"
    dataset.import_record_count = added
    dataset.import_error = None
    return {"dataset_accession": accession, "experiment_accession": "ENCSR381VNR", "records_imported": added,
            "sha256": digest, "downloaded_at": dataset.downloaded_at.isoformat() if dataset.downloaded_at else None,
            "idempotent": True, "species": "Homo sapiens", "assembly": "GRCh38"}


def search_evidence(session: Session, *, query: str | None = None, species: str | None = None,
                    assay: str | None = None, cell_type: str | None = None, dataset: str | None = None,
                    gene_id: str | None = None, transcript_id: str | None = None,
                    assembly: str | None = None, chromosome: str | None = None,
                    start: int | None = None, end: int | None = None, strand: str | None = None,
                    page: int = 1, page_size: int = 25, sort: str = "coordinate") -> dict[str, object]:
    if page < 1 or not 1 <= page_size <= 100:
        raise ValueError("page 必须大于零，page_size 范围为 1–100。")
    if sort not in {"coordinate", "source"}:
        raise ValueError("sort 仅支持 coordinate 或 source。")
    q = select(BindingEvidence, RBPRecord, EvidenceExperiment, EvidenceDataset, EvidenceReference).join(
        RBPRecord, BindingEvidence.rbp_id == RBPRecord.rbp_id).join(
        EvidenceExperiment, BindingEvidence.experiment_id == EvidenceExperiment.experiment_id).join(
        EvidenceDataset, BindingEvidence.dataset_id == EvidenceDataset.dataset_id).join(
        EvidenceReference, BindingEvidence.reference_id == EvidenceReference.reference_id)
    filters = []
    if query:
        like = f"%{query.strip()}%"
        filters.append(or_(RBPRecord.name.ilike(like), RBPRecord.gene_symbol.ilike(like),
                           RBPRecord.gene_id == query.strip(), RBPRecord.uniprot_id == query.strip(),
                           EvidenceExperiment.accession == query.strip(), EvidenceDataset.accession == query.strip()))
    if species: filters.append(RBPRecord.species == species)
    if assay: filters.append(EvidenceExperiment.assay == assay)
    if cell_type: filters.append(EvidenceExperiment.cell_type == cell_type)
    if dataset: filters.append(EvidenceDataset.accession == dataset)
    if gene_id: filters.append(BindingEvidence.gene_id == gene_id)
    if transcript_id: filters.append(BindingEvidence.transcript_id == transcript_id)
    if assembly: filters.append(BindingEvidence.genome_assembly == assembly)
    if chromosome: filters.append(BindingEvidence.chromosome == chromosome)
    if strand: filters.append(BindingEvidence.strand == strand)
    if (start is None) != (end is None): raise ValueError("区域查询必须同时提供 start 和 end。")
    if start is not None:
        if start < 0 or end is None or end <= start or not assembly or not chromosome:
            raise ValueError("区域查询需提供合法坐标、物种/assembly 和染色体。")
        filters.append(and_(BindingEvidence.start < end, BindingEvidence.end > start))
    if filters: q = q.where(*filters)
    count = session.scalar(select(func.count()).select_from(q.subquery())) or 0
    order = (BindingEvidence.start, BindingEvidence.end) if sort == "coordinate" else (EvidenceExperiment.accession, BindingEvidence.source_record_id)
    rows = session.execute(q.order_by(*order).offset((page - 1) * page_size).limit(page_size)).all()
    items = [evidence_view(*row) for row in rows]
    return {"items": items, "page": page, "page_size": page_size, "total": count,
            "pages": (count + page_size - 1) // page_size}


def evidence_view(evidence: BindingEvidence, rbp: RBPRecord, experiment: EvidenceExperiment,
                  dataset: EvidenceDataset, reference: EvidenceReference) -> dict[str, object]:
    return {"evidence_id": evidence.evidence_id,
            "evidence_type": "experimental_clip_peak", "rbp": {"name": rbp.name, "gene_symbol": rbp.gene_symbol,
            "gene_id": rbp.gene_id, "uniprot_id": rbp.uniprot_id, "species": rbp.species},
            "target_type": evidence.target_type, "gene_id": evidence.gene_id, "transcript_id": evidence.transcript_id,
            "experiment": {"accession": experiment.accession, "assay": experiment.assay, "species": experiment.species,
            "cell_type": experiment.cell_type, "conditions": experiment.conditions, "replicates": experiment.replicate_info},
            "genome_assembly": evidence.genome_assembly, "chromosome": evidence.chromosome,
            "start": evidence.start, "end": evidence.end, "strand": evidence.strand,
            "coordinate_system": evidence.coordinate_system, "raw_score": evidence.raw_score,
            "score_type": evidence.score_type, "dataset": {"accession": dataset.accession, "name": dataset.name,
            "source": dataset.source, "version": dataset.version, "license": dataset.license_info,
            "sha256": dataset.sha256, "state": dataset.import_state},
            "source": {"source_url": reference.source_url, "source_record_id": evidence.source_record_id,
            "raw_fields": evidence.raw_fields, "raw_metadata": reference.raw_metadata}}


def evidence_detail(session: Session, evidence_id: str) -> dict[str, object] | None:
    row = session.execute(select(BindingEvidence, RBPRecord, EvidenceExperiment, EvidenceDataset, EvidenceReference)
        .join(RBPRecord, BindingEvidence.rbp_id == RBPRecord.rbp_id)
        .join(EvidenceExperiment, BindingEvidence.experiment_id == EvidenceExperiment.experiment_id)
        .join(EvidenceDataset, BindingEvidence.dataset_id == EvidenceDataset.dataset_id)
        .join(EvidenceReference, BindingEvidence.reference_id == EvidenceReference.reference_id)
        .where(BindingEvidence.evidence_id == evidence_id)).first()
    return evidence_view(*row) if row else None


def associate_sample(session: Session, *, sample_id: str, species: str, basis: str,
                     gene_id: str | None = None, transcript_id: str | None = None,
                     assembly: str | None = None, chromosome: str | None = None,
                     start: int | None = None, end: int | None = None,
                     strand: str | None = None, identifier_source: str) -> dict[str, object]:
    from riboreg_platform_core.infrastructure.models import RNASample
    if session.get(RNASample, sample_id) is None: raise LookupError("RNA 样本不存在。")
    if basis not in {"gene_id", "transcript_id", "genomic_interval"}: raise ValueError("不支持的关联依据。")
    if basis == "gene_id" and not gene_id: raise ValueError("Gene ID 关联必须提供 gene_id。")
    if basis == "transcript_id" and not transcript_id: raise ValueError("Transcript ID 关联必须提供 transcript_id，含版本号时原样保留。")
    if basis == "genomic_interval" and (not assembly or not chromosome or start is None or end is None or
                                          start < 0 or end <= start or strand not in {"+", "-"}):
        raise ValueError("基因组区间关联必须提供 assembly、染色体、方向及合法的 0-based half-open 区间。")
    item = SampleEvidenceLink(link_id=str(uuid4()), sample_id=sample_id, species=species, basis=basis,
        gene_id=gene_id, transcript_id=transcript_id, assembly=assembly, chromosome=chromosome,
        start=start, end=end, strand=strand, coordinate_system="BED 0-based half-open" if basis == "genomic_interval" else None,
        identifier_source=identifier_source, uncertainty="用户显式提供的标识；未由序列相似性推断")
    session.add(item); session.flush()
    return {"link_id": item.link_id, "sample_id": sample_id, "species": species, "basis": basis,
            "identifier_source": identifier_source, "uncertainty": item.uncertainty,
            "warning": "此关联只用于精确标识或坐标条件筛选，不表示所有条件下必然结合。"}


def search_for_sample(session: Session, link: SampleEvidenceLink, *, page: int = 1, page_size: int = 25) -> dict[str, object]:
    filters = [RBPRecord.species == link.species]
    if link.basis == "gene_id": filters.append(BindingEvidence.gene_id == link.gene_id)
    elif link.basis == "transcript_id": filters.append(BindingEvidence.transcript_id == link.transcript_id)
    else:
        filters.extend([BindingEvidence.genome_assembly == link.assembly, BindingEvidence.chromosome == link.chromosome,
                        BindingEvidence.start < link.end, BindingEvidence.end > link.start,
                        or_(BindingEvidence.strand == link.strand, BindingEvidence.strand.is_(None))])
    # Existing ENCODE peak data contains no transcript/gene IDs: exact identifiers therefore return no match.
    query = select(BindingEvidence.evidence_id).join(RBPRecord).where(*filters)
    count = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    ids = session.scalars(query.order_by(BindingEvidence.start, BindingEvidence.evidence_id)
                          .offset((page - 1) * page_size).limit(page_size)).all()
    items = [evidence_detail(session, evidence_id) for evidence_id in ids]
    return {"items": items, "page": page, "page_size": page_size, "total": count,
            "association_basis": link.basis, "species": link.species,
            "note": "精确标识关联；RNA 序列或 Stage 3 结构映射本身不会生成实验支持。"}
