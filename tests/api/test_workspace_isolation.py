from riboreg_api.main import app, database_engine, task_queue
from riboreg_platform_core.domain.task_state import TaskStatus
from tests.api.test_support import VisitorTestClient


def test_visitor_workspaces_isolate_projects_tasks_artifacts_and_reports(monkeypatch, tmp_path):
    monkeypatch.setenv("RIBOREG_DATABASE_PATH", str(tmp_path / "visitors.db"))
    monkeypatch.setenv("RIBOREG_AUTO_MIGRATE", "true")
    database_engine.cache_clear(); task_queue.cache_clear()
    with VisitorTestClient(app) as visitor_a, VisitorTestClient(app) as visitor_b:
        project = visitor_a.post("/api/v1/projects", json={"name": "A private project"}).json()
        sample = visitor_a.post(f"/api/v1/projects/{project['project_id']}/samples", json={"name": "A sample"}).json()
        version = visitor_a.post(f"/api/v1/samples/{sample['sample_id']}/sequences",
                                 json={"fasta": ">record\nACGU"}).json()[0]
        queued = visitor_a.post("/api/v1/tasks", headers={"Idempotency-Key": "visitor-a-task-0001"},
                                json={"kind": "sequence_stats", "sequence_version_id": version["sequence_version_id"]})
        assert queued.status_code == 202
        queue = task_queue()
        lease = queue.claim_next("test-worker")
        assert lease and lease.task_id == queued.json()["task_id"]
        from riboreg_worker.main import run_task
        assert queue.finish(lease, TaskStatus.SUCCEEDED, run_task(lease.payload))
        report = visitor_a.post("/api/v1/reports", json={"task_id": lease.task_id})
        assert report.status_code == 201
        artifact = visitor_a.post("/api/v1/artifacts?project_id=" + project["project_id"],
                                  headers={"X-Filename": "private.txt", "Content-Type": "text/plain"},
                                  content=b"A only")
        assert artifact.status_code == 201

        assert visitor_b.get("/api/v1/projects").json() == []
        assert visitor_b.get(f"/api/v1/projects/{project['project_id']}/samples").status_code == 404
        assert visitor_b.get(f"/api/v1/samples/{sample['sample_id']}/sequences").status_code == 404
        assert visitor_b.get(f"/api/v1/tasks/{lease.task_id}").status_code == 404
        assert visitor_b.post(f"/api/v1/tasks/{lease.task_id}/cancel").status_code == 404
        assert visitor_b.post(f"/api/v1/tasks/{lease.task_id}/retry").status_code == 404
        assert visitor_b.get(f"/api/v1/artifacts/{artifact.json()['artifact_id']}").status_code == 404
        assert visitor_b.get(f"/api/v1/reports/{report.json()['report_id']}").status_code == 404
        assert visitor_b.get("/api/v1/reports").json() == []
        assert visitor_a.get("/api/v1/projects").json()[0]["project_id"] == project["project_id"]
        assert visitor_a.get("/api/v1/visitor/export").json()["projects"][0]["project_id"] == project["project_id"]


def test_guest_mutation_requires_csrf_and_admin_routes_are_private(monkeypatch, tmp_path):
    monkeypatch.setenv("RIBOREG_DATABASE_PATH", str(tmp_path / "security.db"))
    monkeypatch.setenv("RIBOREG_AUTO_MIGRATE", "true")
    monkeypatch.delenv("RIBOREG_ADMIN_TOKEN", raising=False)
    database_engine.cache_clear(); task_queue.cache_clear()
    with VisitorTestClient(app) as visitor:
        response = visitor.post("/api/v1/projects", json={"name": "blocked"}, headers={"X-CSRF-Token": "wrong"})
        assert response.status_code == 403
        assert visitor.post("/api/v1/reference-motifs/cisbp-rna/M00087_2.00/import").status_code == 404
        assert visitor.get("/api/v1/reference-motifs").status_code == 200
