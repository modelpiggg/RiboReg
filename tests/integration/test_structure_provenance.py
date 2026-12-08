from sqlalchemy import select
from sqlalchemy.orm import Session

from riboreg_platform_core.application.structure_mapping_service import (
    list_structure_assets,
    save_structure_asset,
)
from riboreg_platform_core.infrastructure.database import make_engine
from riboreg_platform_core.infrastructure.models import (
    Base,
    DataSourceRecord,
    Project,
    RNASample,
    StructureAsset,
)


def test_uploaded_structure_source_is_unverified_even_when_user_enters_pdb_accession(monkeypatch, tmp_path):
    db_path = tmp_path / "structure-provenance.sqlite3"
    monkeypatch.setenv("RIBOREG_DATABASE_PATH", str(db_path))
    engine = make_engine(db_path)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        project = Project(project_id="project-1", name="provenance test", description=None)
        sample = RNASample(sample_id="sample-1", project_id=project.project_id, name="RNA")
        session.add_all([project, sample])
        session.flush()
        saved = save_structure_asset(
            session, sample.sample_id, "1ehz.pdb", b"ATOM\n",
            source_name="RCSB PDB 1EHZ", accession="1ehz", workspace_id=None,
        )
        session.commit()

        asset = session.get(StructureAsset, saved["structure_asset_id"])
        source = session.get(DataSourceRecord, asset.source_id)
        assert asset.structure_id is None
        assert source.name == "用户提供文件（来源未核验）"
        assert source.source_url is None
        assert source.accession is None
        assert source.retrieved_at is None
        assert source.license == "user-provided; redistribution permissions not verified"
        assert source.metadata_json == {
            "kind": "structure_file",
            "format": "pdb",
            "source_type": "user_provided",
            "source_provider": None,
            "submitted_label": "RCSB PDB 1EHZ",
            "claimed_accession": "1EHZ",
            "source_verified": False,
        }
        listed = list_structure_assets(session, sample.sample_id)[0]
        assert listed["claimed_accession"] == "1EHZ"
        assert listed["source_verified"] is False
        assert saved["sha256"]
    engine.dispose()
