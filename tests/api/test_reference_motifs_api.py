import sqlite3
from pathlib import Path

import pytest

from riboreg_api.main import app, database_engine, task_queue
from riboreg_bioengine.reference_motifs import default_source_path
from riboreg_platform_core.domain.task_state import TaskStatus
from tests.api.test_support import VisitorTestClient


DEMO_DB = Path("runtime-data/stage5-public-demo.db")


@pytest.mark.skipif(not default_source_path().is_file(), reason="CISBP-RNA source file is not locally available")
@pytest.mark.skipif(not DEMO_DB.is_file(), reason="isolated 1EHZ source database is not locally available")
def test_official_reference_motif_import_worker_persistence_and_provenance(monkeypatch, tmp_path):
    monkeypatch.setenv("RIBOREG_DATABASE_PATH", str(tmp_path / "reference-motif.db"))
    monkeypatch.setenv("RIBOREG_AUTO_MIGRATE", "true")
    monkeypatch.setenv("RIBOREG_ADMIN_TOKEN", "isolated-test-admin-token")
    task_queue.cache_clear()
    database_engine.cache_clear()
    with sqlite3.connect(f"file:{DEMO_DB.resolve().as_posix()}?mode=ro", uri=True) as source:
        sequence = source.execute("select normalized_sequence from sequence_versions limit 1").fetchone()[0]
    assert len(sequence) == 76 and sequence[24] == "C"

    with VisitorTestClient(app) as client:
        assert client.get("/api/v1/reference-motifs").json() == []
        admin_headers = {"X-RiboReg-Admin-Token": "isolated-test-admin-token"}
        imported = client.post("/api/v1/reference-motifs/cisbp-rna/M00087_2.00/import", headers=admin_headers)
        assert imported.status_code == 201
        assert imported.json()["created"] is True
        assert imported.json()["sha256"] == "335842db0bd982cd04068aef8ae20fe99fefc5cf93819211a3124900416203c7"
        assert imported.json()["sequence_length"] == 7
        assert imported.json()["evidence_type"] == "Direct"
        assert client.post("/api/v1/reference-motifs/cisbp-rna/M00087_2.00/import", headers=admin_headers).json()["created"] is False
        assert client.get("/api/v1/reference-motifs").json()[0]["motif_id"] == "M00087_2.00"

        project = client.post("/api/v1/projects", json={"name": "1EHZ 公开技术验证"}).json()
        sample = client.post(f"/api/v1/projects/{project['project_id']}/samples", json={"name": "酵母 tRNA-Phe 链 A"}).json()
        version = client.post(f"/api/v1/samples/{sample['sample_id']}/sequences", json={"fasta": f">1EHZ_chain_A\n{sequence}"}).json()[0]
        task_response = client.post("/api/v1/tasks", headers={"Idempotency-Key": "cisbp-srsf9-1ehz-001"}, json={
            "kind": "snv_analysis", "sequence_version_id": version["sequence_version_id"],
            "snv_position": 25, "snv_ref": "C", "snv_alt": "A", "reference_motif_id": "M00087_2.00",
            "parameters": {"temperature_c": 37, "threshold_bits": 1.0,
                           "background": {"A": 0.25, "C": 0.25, "G": 0.25, "U": 0.25}},
        })
        assert task_response.status_code == 202
        queue = task_queue()
        lease = queue.claim_next("reference-motif-test-worker")
        assert lease and lease.task_id == task_response.json()["task_id"]
        result = __import__("riboreg_worker.main", fromlist=["run_task"]).run_task(lease.payload)
        assert result["motif_analysis"]["motifs"][0]["motif_id"] == "M00087_2.00"
        assert result["motif_analysis"]["motifs"][0]["source_metadata"]["database"] == "CISBP-RNA"
        assert result["motif_analysis"]["motifs"][0]["source_metadata"]["assay_type"] == "RNAcompete"
        assert len(result["motif_analysis"]["motifs"][0]["wt_hits"]) == 3
        assert len(result["motif_analysis"]["motifs"][0]["mut_hits"]) == 4
        assert result["motif_analysis"]["differences"]["gained"] == [
            {"motif_id": "M00087_2.00", "start": 21, "end": 28, "strand": "+",
             "score_bits": pytest.approx(2.2223925775779), "state": "Gained"},
        ]
        assert result["motif_analysis"]["parameters"]["background"] == {"A": 0.25, "C": 0.25, "G": 0.25, "U": 0.25}
        assert queue.finish(lease, TaskStatus.SUCCEEDED, result)
        persisted = client.get(f"/api/v1/tasks/{lease.task_id}").json()
        assert persisted["status"] == "Succeeded"
        assert persisted["result"]["motif_analysis"]["motifs"][0]["source_metadata"]["sha256"] == imported.json()["sha256"]
        assert client.get("/api/v1/rbp/evidence").json()["total"] == 0
