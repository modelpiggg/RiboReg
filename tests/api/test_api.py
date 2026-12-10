from pathlib import Path

import pytest

from riboreg_api import main as api_main
from riboreg_api.main import app, database_engine, task_queue
from riboreg_platform_core.domain.task_state import TaskStatus
from tests.api.test_support import VisitorTestClient, request_for_workspace



def client_for(monkeypatch, tmp_path):
    monkeypatch.setenv("RIBOREG_DATABASE_PATH", str(tmp_path / "riboreg.db"))
    monkeypatch.setenv("RIBOREG_AUTO_MIGRATE", "true")
    task_queue.cache_clear()
    database_engine.cache_clear()
    return VisitorTestClient(app)




def test_project_sequence_task_result_persistence_api_chain(monkeypatch, tmp_path):
    with client_for(monkeypatch, tmp_path) as client:
        health = client.get("/api/v1/healthz")
        assert health.status_code == 200 and health.json()["database"] == "sqlite"
        project = client.post("/api/v1/projects", json={"name": "本地验证项目"}).json()
        sample = client.post(f"/api/v1/projects/{project['project_id']}/samples", json={"name": "样本一"}).json()
        sequences = client.post(
            f"/api/v1/samples/{sample['sample_id']}/sequences",
            json={"fasta": ">record one\nACGU\n>record two\nGGGAAACCC"},
        )
        assert sequences.status_code == 201
        assert len(sequences.json()) == 2
        first = sequences.json()[0]
        assert first["original_sequence"] == "ACGU"
        assert first["normalized_sequence"] == "ACGU"
        task = client.post("/api/v1/tasks", headers={"Idempotency-Key": "api-persist-task-01"},
                           json={"kind": "sequence_stats", "sequence_version_id": first["sequence_version_id"]})
        assert task.status_code == 202
        assert client.get("/api/v1/tasks").json()[0]["task_id"] == task.json()["task_id"]
        from riboreg_worker.main import run_task
        queue = task_queue()
        lease = queue.claim_next("integration-worker")
        assert lease and lease.task_id == task.json()["task_id"]
        result = run_task(lease.payload)
        assert result["length"] == 4
        assert queue.finish(lease, TaskStatus.SUCCEEDED, result)
        # Reopen the same file through a fresh engine and the same visitor cookie,
        # as a new process/browser session would. A new identity must stay isolated.
        database_file = (tmp_path / "riboreg.db").resolve()
        old_engine = database_engine()
        assert Path(old_engine.url.database).resolve() == database_file
        old_engine.dispose()
        database_engine.cache_clear()
        task_queue.cache_clear()
        new_engine = database_engine()
        assert new_engine is not old_engine
        assert Path(new_engine.url.database).resolve() == database_file
        with VisitorTestClient(app, cookies=client.cookies) as reopened:
            assert reopened.workspace_id == client.workspace_id
            assert len(reopened.get("/api/v1/projects").json()) == 1
            assert len(reopened.get(f"/api/v1/samples/{sample['sample_id']}/sequences").json()) == 2
            persisted = reopened.get(f"/api/v1/tasks/{task.json()['task_id']}").json()
            assert persisted["status"] == "Succeeded"
            assert persisted["result"]["length"] == 4
            assert persisted["provenance"]["sequence_version_id"] == first["sequence_version_id"]
            assert persisted["provenance"]["algorithm"]["name"] == "sequence_stats"
            assert persisted["provenance"]["source"]["name"] == "user-provided FASTA"


def test_sequence_endpoint_returns_real_composition_and_rejects_dna(monkeypatch, tmp_path):
    with client_for(monkeypatch, tmp_path) as client:
        response = client.post("/api/v1/analysis/sequence", json={"sequence": "ACGU"})
        assert response.status_code == 200
        assert response.json()["length"] == 4
        assert response.json()["gc_percent_canonical"] == 50.0
        assert response.json()["evidence_type"] == "algorithmic_result"
        assert client.post("/api/v1/analysis/sequence", json={"sequence": "ACGT"}).status_code == 422


def test_immediate_analysis_honors_selected_mode_without_creating_project(monkeypatch, tmp_path):
    with client_for(monkeypatch, tmp_path) as client:
        mfe = client.post("/api/v1/analysis/sequence", json={
            "sequence": "GGGAAACCC", "kind": "vienna_mfe",
        })
        assert mfe.status_code == 200
        assert mfe.json()["engine"] == "ViennaRNA"
        assert mfe.json()["dot_bracket"]
        assert mfe.json()["evidence_type"] == "algorithmic_result"

        pwm = client.post("/api/v1/analysis/sequence", json={
            "sequence": "ACGU", "kind": "pwm_scan",
            "pwm": [{"A": 1.0, "C": 0.0, "G": 0.0, "U": 0.0}],
        })
        assert pwm.status_code == 200
        assert pwm.json()["method"] == "user-provided PWM log-odds scan"
        assert pwm.json()["hits"] == [{"start": 0, "end": 1, "score_bits": 2.0}]
        assert client.get("/api/v1/projects").json() == []


def test_pwm_task_api_accepts_columns_and_persists_result_parameters(monkeypatch, tmp_path):
    with client_for(monkeypatch, tmp_path) as client:
        task = client.post("/api/v1/tasks", headers={"Idempotency-Key": "pwm-columns-api-01"}, json={
            "kind": "pwm_scan", "sequence": "ACGU",
            "pwm": [{"A": 1.0, "C": 0.0, "G": 0.0, "U": 0.0}],
            "parameters": {"threshold_bits": 1.5},
        })
        assert task.status_code == 202
        lease = task_queue().claim_next("api-pwm-test")
        assert lease and lease.task_id == task.json()["task_id"]
        from riboreg_worker.main import run_task
        result = run_task(lease.payload)
        assert result["hits"] == [{"start": 0, "end": 1, "score_bits": 2.0}]
        assert task_queue().finish(lease, TaskStatus.SUCCEEDED, result)
        persisted = client.get(f"/api/v1/tasks/{lease.task_id}").json()
        assert persisted["kind"] == "pwm_scan"
        assert persisted["result"]["hits"] == result["hits"]
        assert persisted["provenance"]["algorithm"]["parameters"] == {"threshold_bits": 1.5}


def test_pwm_task_api_worker_executes_multi_pwm_payload(monkeypatch, tmp_path):
    import json
    from pathlib import Path
    from riboreg_platform_core.domain.task_state import TaskStatus
    from riboreg_worker.main import run_task

    pwms = json.loads(Path("examples/synthetic-pwm.json").read_text(encoding="utf-8"))
    with client_for(monkeypatch, tmp_path) as client:
        task = client.post("/api/v1/tasks", headers={"Idempotency-Key": "pwm-multi-api-01"}, json={
            "kind": "pwm_scan", "sequence": "ACG", "pwms": pwms,
        })
        assert task.status_code == 202
        lease = task_queue().claim_next("api-pwm-multi-test")
        assert lease and lease.task_id == task.json()["task_id"]
        result = run_task(lease.payload)
        assert [(hit["start"], hit["end"]) for hit in result["hits"]] == [(0, 3)]
        assert result["hits"][0]["motif_id"] == "SYNTHETIC-DEMO-1"
        assert task_queue().finish(lease, TaskStatus.SUCCEEDED, result)
        persisted = client.get(f"/api/v1/tasks/{lease.task_id}").json()
        assert persisted["status"] == "Succeeded"
        assert persisted["result"]["hits"] == result["hits"]


def test_failed_task_api_returns_persisted_owner_error_detail(monkeypatch, tmp_path):
    with client_for(monkeypatch, tmp_path) as client:
        task = client.post("/api/v1/tasks", headers={"Idempotency-Key": "task-error-detail-01"}, json={
            "kind": "sequence_stats", "sequence": "ACGU",
        }).json()
        lease = task_queue().claim_next("api-error-detail-test")
        assert lease and lease.task_id == task["task_id"]
        task_queue().fail_or_retry(lease, "ValueError", retryable=False,
                                   error_message="输入格式不正确。")
        response = client.get(f"/api/v1/tasks/{lease.task_id}")
        assert response.status_code == 200
        assert response.json()["error_code"] == "ValueError"
        assert response.json()["error_message"] == "输入格式不正确。"


def test_snv_worker_task_requires_saved_sequence_and_persists_wt_mut_result(monkeypatch, tmp_path):
    """Exercise API route functions in-process to avoid Windows socketpair setup."""
    from riboreg_api.main import ProjectRequest, SampleRequest, SequenceUpload, TaskRequest
    from riboreg_api.main import project_create, sample_create, sequence_save, create_task, task_get
    from riboreg_api.main import session_factory, transaction
    from riboreg_api.workspace_security import issue_workspace
    from riboreg_worker.main import run_task

    monkeypatch.setenv("RIBOREG_DATABASE_PATH", str(tmp_path / "riboreg-snv.db"))
    task_queue.cache_clear(); database_engine.cache_clear()
    # Use the application's standard Alembic startup before accessing route functions.
    from riboreg_api.main import migrate_database
    migrate_database()
    with transaction(session_factory(database_engine())) as session:
        workspace, _, _ = issue_workspace(session)
        request = request_for_workspace(workspace.workspace_id, method="POST")
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as rejection:
        create_task(TaskRequest(kind="snv_analysis", sequence="GGGAAACCC", snv_position=1,
                                snv_ref="G", snv_alt="A"), request,
                    idempotency_key="snv-needs-version-01")
    assert rejection.value.status_code == 422

    project = project_create(ProjectRequest(name="SNV API 验证"), request)
    sample = sample_create(project["project_id"], SampleRequest(name="公开验证样本"), request)
    version = sequence_save(sample["sample_id"], SequenceUpload(fasta=">synthetic unit fixture\nGGGAAACCC"), request)[0]
    with pytest.raises(HTTPException) as mismatch:
        create_task(TaskRequest(kind="snv_analysis", sequence_version_id=version["sequence_version_id"],
                                snv_position=1, snv_ref="A", snv_alt="C"), request,
                    idempotency_key="snv-ref-mismatch-01")
    assert mismatch.value.status_code == 422 and "REF" in mismatch.value.detail
    task = create_task(TaskRequest(kind="snv_analysis", sequence_version_id=version["sequence_version_id"],
                                   snv_position=1, snv_ref="G", snv_alt="A"), request,
                       idempotency_key="snv-task-api-test-01")
    lease = task_queue().claim_next("snv-api-worker")
    assert lease and lease.task_id == task["task_id"]
    result = run_task(lease.payload)
    assert result["snv"]["position"] == 1
    assert result["snv"]["sequence_version_id"] == version["sequence_version_id"]
    assert result["wt"]["sequence"] == "GGGAAACCC"
    assert result["mut"]["sequence"] == "AGGAAACCC"
    assert result["motif_analysis"]["executed"] is False
    assert result["delta_mfe_kcal_mol"] == result["mut"]["mfe_kcal_mol"] - result["wt"]["mfe_kcal_mol"]
    assert task_queue().finish(lease, TaskStatus.SUCCEEDED, result)
    persisted = task_get(lease.task_id, request)
    assert persisted["status"] == "Succeeded"
    assert persisted["result"]["structure_difference"]["coordinate_system"] == "1-based"
    assert persisted["provenance"]["sequence_version_id"] == version["sequence_version_id"]


def test_immediate_snv_analysis_validates_reference_and_can_compare_pwm(monkeypatch, tmp_path):
    from fastapi import HTTPException
    from riboreg_api.main import SequenceRequest, sequence_analysis
    monkeypatch.setenv("RIBOREG_DATABASE_PATH", str(tmp_path / "riboreg-immediate-snv.db"))
    task_queue.cache_clear(); database_engine.cache_clear()
    with pytest.raises(HTTPException) as error:
        sequence_analysis(SequenceRequest(sequence="ACGU", kind="snv_analysis", snv_position=2,
                                          snv_ref="A", snv_alt="G"))
    assert error.value.status_code == 422 and "REF" in error.value.detail
    result = sequence_analysis(SequenceRequest(sequence="ACGUACGU", kind="snv_analysis", snv_position=1,
                                               snv_ref="A", snv_alt="C",
                                               pwm=[{"A": 0.97, "C": 0.01, "G": 0.01, "U": 0.01}],
                                               parameters={"threshold_bits": 0.0}))
    assert result["motif_analysis"]["executed"] is True
    assert "gained" in result["motif_analysis"]["differences"]
    assert result["wt"]["dot_bracket"] and result["mut"]["dot_bracket"]


def test_snv_pwm_task_http_worker_result_persists_with_effective_background(monkeypatch, tmp_path):
    """Exercise the real API task handler, worker, and file-backed SQLite without sockets."""
    from riboreg_api.main import ProjectRequest, SampleRequest, SequenceUpload, TaskRequest
    from riboreg_api.main import create_task, migrate_database, project_create, sample_create, sequence_save, task_get
    from riboreg_api.main import session_factory, transaction
    from riboreg_api.workspace_security import issue_workspace
    from riboreg_worker.main import run_task

    monkeypatch.setenv("RIBOREG_DATABASE_PATH", str(tmp_path / "riboreg-snv-pwm.db"))
    task_queue.cache_clear(); database_engine.cache_clear()
    migrate_database()
    with transaction(session_factory(database_engine())) as session:
        workspace, _, _ = issue_workspace(session)
        request = request_for_workspace(workspace.workspace_id, method="POST")
    project = project_create(ProjectRequest(name="PWM API 隔离验收"), request)
    sample = sample_create(project["project_id"], SampleRequest(name="合成算法测试序列"), request)
    sequence = sequence_save(sample["sample_id"], SequenceUpload(fasta=">synthetic algorithm fixture\nACGUACGU"), request)[0]

    task = create_task(TaskRequest(
        kind="snv_analysis", sequence_version_id=sequence["sequence_version_id"],
        snv_position=1, snv_ref="A", snv_alt="C",
        pwms=[
            {"motif_id": "A-only", "name": "A preference test", "matrix": [{"A": 1.0, "C": 0.0, "G": 0.0, "U": 0.0}]},
            {"motif_id": "C-only", "name": "C preference test", "matrix": [{"A": 0.0, "C": 1.0, "G": 0.0, "U": 0.0}]},
        ],
    ), request, idempotency_key="stage51-pwm-handler-001")
    queue = task_queue()
    lease = queue.claim_next("stage51-isolated-worker")
    assert lease and lease.task_id == task["task_id"]
    result = run_task(lease.payload)
    assert [item["motif_id"] for item in result["motif_analysis"]["motifs"]] == ["A-only", "C-only"]
    assert result["motif_analysis"]["differences"]["lost"]
    assert result["motif_analysis"]["differences"]["gained"]
    assert result["parameters"]["pwm_background"] == {base: 0.25 for base in "ACGU"}
    assert queue.finish(lease, TaskStatus.SUCCEEDED, result)

    persisted = task_get(task["task_id"], request)
    assert persisted["status"] == "Succeeded"
    assert persisted["result"]["motif_analysis"]["parameters"]["background"] == {base: 0.25 for base in "ACGU"}
    assert persisted["result"]["motif_analysis"]["motifs"] == result["motif_analysis"]["motifs"]


def test_cancel_task_api(monkeypatch, tmp_path):
    with client_for(monkeypatch, tmp_path) as client:
        task = client.post("/api/v1/tasks", headers={"Idempotency-Key": "cancel-task-api-01"},
                           json={"kind": "sequence_stats", "sequence": "ACGU"}).json()
        cancelled = client.post(f"/api/v1/tasks/{task['task_id']}/cancel")
        assert cancelled.status_code == 200 and cancelled.json()["status"] == "Cancelled"


def test_artifact_upload_download_metadata_and_hash(monkeypatch, tmp_path):
    with client_for(monkeypatch, tmp_path) as client:
        content = b"public-test-artifact"
        stored = client.post("/api/v1/artifacts?filename=readme.txt", content=content,
                             headers={"X-Filename": "readme.txt", "Content-Type": "text/plain"})
        assert stored.status_code == 201
        metadata = stored.json()
        assert metadata["size_bytes"] == len(content)
        downloaded = client.get(f"/api/v1/artifacts/{metadata['artifact_id']}")
        assert downloaded.content == content


def test_structure_listing_uses_read_quota_and_uploads_remain_limited(monkeypatch, tmp_path):
    monkeypatch.setattr(api_main, "_request_buckets", {})
    with client_for(monkeypatch, tmp_path) as client:
        project = client.post("/api/v1/projects", json={"name": "结构列表限流回归"}).json()
        sample = client.post(
            f"/api/v1/projects/{project['project_id']}/samples", json={"name": "结构样本"}
        ).json()
        api_main._request_buckets.clear()

        listing = f"/api/v1/samples/{sample['sample_id']}/structures"
        responses = [client.get(listing) for _ in range(13)]
        assert all(response.status_code == 200 for response in responses)
        assert not any(bucket[1] == "upload" for bucket in api_main._request_buckets)

        api_main._request_buckets.clear()
        uploads = [client.post(listing, content=b"", headers={"X-Filename": "invalid.pdb"}) for _ in range(13)]
        assert all(response.status_code == 422 for response in uploads[:12])
        assert uploads[12].status_code == 429


def test_private_api_read_limit_is_isolated_by_workspace(monkeypatch, tmp_path):
    monkeypatch.setattr(api_main, "_request_buckets", {})
    monkeypatch.setattr(api_main, "_WORKSPACE_API_REQUEST_LIMIT_PER_MINUTE", 2)
    monkeypatch.setattr(api_main, "_CLIENT_API_REQUEST_LIMIT_PER_MINUTE", 10)
    with client_for(monkeypatch, tmp_path) as first:
        with VisitorTestClient(app) as second:
            first_reads = [first.get("/api/v1/projects") for _ in range(3)]
            assert [response.status_code for response in first_reads] == [200, 200, 429]
            assert second.get("/api/v1/projects").status_code == 200


def test_failed_task_manual_retry_creates_linked_task(monkeypatch, tmp_path):
    with client_for(monkeypatch, tmp_path) as client:
        original = client.post("/api/v1/tasks", headers={"Idempotency-Key": "retry-task-api-01"},
                               json={"kind": "sequence_stats", "sequence": "ACGU"}).json()
        lease = task_queue().claim_next("test-failure")
        assert lease
        task_queue().fail_or_retry(lease, "permanent", retryable=False)
        retried = client.post(f"/api/v1/tasks/{original['task_id']}/retry")
        assert retried.status_code == 202
        assert retried.json()["retry_of_task_id"] == original["task_id"]
        assert client.get(f"/api/v1/tasks/{retried.json()['task_id']}").json()["status"] == "Queued"


def test_real_structure_mapping_task_and_confirmed_candidate_persistence(monkeypatch, tmp_path):
    from pathlib import Path
    structure_path = Path("runtime-data/validation/1EHZ.pdb")
    if not structure_path.is_file():
        import pytest
        pytest.skip("本机 RCSB 1EHZ 验证样例未安装")
    with client_for(monkeypatch, tmp_path) as client:
        project = client.post("/api/v1/projects", json={"name": "结构映射验证"}).json()
        sample = client.post(f"/api/v1/projects/{project['project_id']}/samples", json={"name": "tRNA-Phe"}).json()
        chain = "GCGGAUUUAGCUCAGUUGGGAGAGCGCCAGACUGAAGAUCUGGAGGUCCUGUGUUCGAUCCACAGAAUUCGCACCA"
        sequence = client.post(f"/api/v1/samples/{sample['sample_id']}/sequences", json={"fasta": f">1EHZ chain A\n{chain}"}).json()[0]
        uploaded = client.post(
            f"/api/v1/samples/{sample['sample_id']}/structures?source_name=RCSB%20PDB%201EHZ&accession=1EHZ",
            content=structure_path.read_bytes(), headers={"X-Filename": "1EHZ.pdb"},
        )
        assert uploaded.status_code == 201
        assert uploaded.json()["sha256"]
        mapping_task = client.post("/api/v1/structure-mapping-tasks", headers={"Idempotency-Key": "map-1ehz-real-001"}, json={
            "sequence_version_id": sequence["sequence_version_id"],
            "structure_asset_id": uploaded.json()["structure_asset_id"],
        })
        assert mapping_task.status_code == 202
        from riboreg_worker.main import run_task
        queue = task_queue()
        lease = queue.claim_next("mapping-integration-worker")
        assert lease and lease.task_id == mapping_task.json()["task_id"]
        result = run_task(lease.payload)
        assert result["status"] == "matched"
        assert result["candidates"][0]["match_type"] == "exact"
        assert result["candidates"][0]["mapping"][0]["auth_seq_id"] == "1"
        assert result["candidates"][0]["mapping"][-1]["auth_seq_id"] == "76"
        assert result["candidates"][0]["mapping"][0]["observed"] is True
        assert queue.finish(lease, TaskStatus.SUCCEEDED, result)
        persisted = client.get(f"/api/v1/tasks/{lease.task_id}").json()
        assert persisted["result"]["structure_sha256"] == uploaded.json()["sha256"]
        assert persisted["result"]["structure_source"]["accession"] == "1EHZ"
        candidate = persisted["result"]["candidates"][0]
        selection = client.post(f"/api/v1/tasks/{lease.task_id}/mapping-selection", json={
            "candidate_key": candidate["candidate_key"], "confirm_selection": False,
        })
        assert selection.status_code == 200
        persisted_selection = client.get(f"/api/v1/tasks/{lease.task_id}").json()["mapping_selection"]
        assert persisted_selection["candidate_key"] == candidate["candidate_key"]
        assert persisted_selection["confirmed_by_user"] is False
