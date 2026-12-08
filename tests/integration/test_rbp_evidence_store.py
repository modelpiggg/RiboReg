from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from riboreg_platform_core.application.rbp_evidence_service import (
    associate_sample, evidence_detail, search_evidence, search_for_sample,
)
from riboreg_platform_core.infrastructure.models import (
    Base, BindingEvidence, EvidenceDataset, EvidenceExperiment, EvidenceReference,
    Project, RBPRecord,
)


def test_experimental_evidence_keeps_source_scores_and_requires_exact_sample_identifier(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'evidence.db').as_posix()}")
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        project_id, sample_id = str(uuid4()), str(uuid4())
        session.add(Project(project_id=project_id, name="测试项目"))
        from riboreg_platform_core.infrastructure.models import RNASample
        session.add(RNASample(sample_id=sample_id, project_id=project_id, name="RNA样本"))
        rbp_id, dataset_id, experiment_id, reference_id, evidence_id = [str(uuid4()) for _ in range(5)]
        session.add(RBPRecord(rbp_id=rbp_id, name="Serine/arginine-rich splicing factor 9",
                              gene_symbol="SRSF9", gene_id=None, uniprot_id=None,
                              species="Homo sapiens", identifier_source="ENCODE target metadata"))
        session.add(EvidenceDataset(dataset_id=dataset_id, accession="ENCFF-test", name="synthetic unit fixture",
            source="Fixture only", source_url="https://example.invalid/fixture", species="Homo sapiens",
            genome_assembly="GRCh38", file_format="bed narrowPeak", coordinate_system="BED 0-based half-open",
            import_state="complete", import_record_count=1, metadata_json={}))
        session.add(EvidenceExperiment(experiment_id=experiment_id, accession="ENCSR-test", dataset_id=dataset_id,
            rbp_id=rbp_id, assay="eCLIP", species="Homo sapiens", cell_type="K562",
            replicate_info={"biological_replicate": 2}, source_url="https://example.invalid/experiment"))
        session.add(EvidenceReference(reference_id=reference_id, dataset_id=dataset_id,
            source_record_id="ENCFF-test:1", source_url="https://example.invalid/file",
            raw_metadata={"coordinate_system": "BED 0-based half-open"}))
        session.add(BindingEvidence(evidence_id=evidence_id, rbp_id=rbp_id, experiment_id=experiment_id,
            dataset_id=dataset_id, reference_id=reference_id, target_type="genomic_interval",
            gene_id=None, transcript_id=None, genome_assembly="GRCh38", chromosome="chr1", start=100, end=130,
            strand=None, coordinate_system="BED 0-based half-open", raw_score="375",
            score_type="narrowPeak.score", source_record_id="ENCFF-test:1", raw_fields={"raw": ["375"]}))
        result = search_evidence(session, query="SRSF9", species="Homo sapiens", assay="eCLIP",
            assembly="GRCh38", chromosome="chr1", start=110, end=120)
        assert result["total"] == 1
        assert result["items"][0]["raw_score"] == "375"
        assert result["items"][0]["coordinate_system"] == "BED 0-based half-open"
        assert result["items"][0]["source"]["source_record_id"] == "ENCFF-test:1"
        assert evidence_detail(session, evidence_id)["evidence_id"] == evidence_id
        assert search_evidence(session, assembly="hg38", chromosome="chr1", start=110, end=120)["total"] == 0
        link = associate_sample(session, sample_id=sample_id, species="Homo sapiens", basis="gene_id",
                                gene_id="ENSG-USER-SUPPLIED", identifier_source="用户提供的版本化注释")
        from riboreg_platform_core.infrastructure.models import SampleEvidenceLink
        stored_link = session.get(SampleEvidenceLink, link["link_id"])
        assert stored_link.gene_id == "ENSG-USER-SUPPLIED"
        assert search_for_sample(session, stored_link)["total"] == 0
    engine.dispose()
