from riboreg_api.main import app, database_engine, task_queue
from tests.api.test_support import VisitorTestClient


def make_client(monkeypatch, tmp_path):
    monkeypatch.setenv("RIBOREG_DATABASE_PATH", str(tmp_path / "stage4-api.db"))
    monkeypatch.setenv("RIBOREG_AUTO_MIGRATE", "true")
    database_engine.cache_clear(); task_queue.cache_clear()
    return VisitorTestClient(app)


def test_evidence_search_empty_state_and_explicit_sample_link(monkeypatch, tmp_path):
    with make_client(monkeypatch, tmp_path) as client:
        assert client.get("/api/v1/rbp/evidence").json() == {
            "items": [], "page": 1, "page_size": 25, "total": 0, "pages": 0,
        }
        project = client.post("/api/v1/projects", json={"name": "Stage4 API test"}).json()
        sample = client.post(f"/api/v1/projects/{project['project_id']}/samples", json={"name": "explicit sample"}).json()
        link = client.post(f"/api/v1/rbp/samples/{sample['sample_id']}/links", json={
            "species": "Homo sapiens", "basis": "gene_id", "gene_id": "ENSG-USER-VERSION",
            "identifier_source": "test fixture: user supplied identifier",
        })
        assert link.status_code == 201
        assert link.json()["uncertainty"] == "用户显式提供的标识；未由序列相似性推断"
        assert client.get(f"/api/v1/rbp/samples/{sample['sample_id']}/evidence").json()["total"] == 0


def test_region_search_requires_assembly_and_import_requires_verified_local_file(monkeypatch, tmp_path):
    monkeypatch.setenv("RIBOREG_ADMIN_TOKEN", "isolated-test-admin-token")
    with make_client(monkeypatch, tmp_path) as client:
        bad_region = client.get("/api/v1/rbp/evidence?chromosome=chr1&start=0&end=10")
        assert bad_region.status_code == 422
        not_staged = client.post("/api/v1/rbp/datasets/ENCFF613UUR/import",
                                 headers={"X-RiboReg-Admin-Token": "isolated-test-admin-token"})
        assert not_staged.status_code == 409
        assert "尚未获取公开数据文件" in not_staged.json()["detail"]
