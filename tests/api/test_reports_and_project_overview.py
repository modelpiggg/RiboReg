from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest

from riboreg_api.main import (
    ReportRequest, database_engine, migrate_database, project_list, report_create,
    report_get, report_list, report_preview, sample_list, task_list,
)
from riboreg_platform_core.application.analysis_service import run_analysis
from riboreg_platform_core.application.project_service import create_project, create_sample, save_fasta
from riboreg_platform_core.domain.task_state import TaskStatus
from riboreg_platform_core.infrastructure.database import session_factory, transaction
from riboreg_platform_core.infrastructure.models import Workspace, utcnow
from riboreg_platform_core.infrastructure.task_queue import SQLiteTaskQueue


def workspace_request(workspace_id: str):
    return SimpleNamespace(state=SimpleNamespace(workspace_id=workspace_id))


def create_test_workspace(session) -> str:
    workspace_id = str(uuid4())
    now = utcnow()
    session.add(Workspace(workspace_id=workspace_id, token_hash=f"token-{workspace_id}",
                          csrf_hash=f"csrf-{workspace_id}", csrf_token="test-csrf-token",
                          is_legacy=False, created_at=now, last_seen_at=now,
                          expires_at=now + timedelta(days=30)))
    return workspace_id


@pytest.fixture
def isolated_api(monkeypatch, tmp_path):
    monkeypatch.setenv("RIBOREG_DATABASE_PATH", str(tmp_path / "acceptance.db"))
    database_engine.cache_clear()
    from riboreg_api.main import task_queue
    task_queue.cache_clear()
    migrate_database()
    yield task_queue
    database_engine().dispose()
    database_engine.cache_clear()
    task_queue.cache_clear()


def test_project_overview_uses_persisted_projects_samples_and_tasks(isolated_api):
    with transaction(session_factory(database_engine())) as session:
        workspace_id = create_test_workspace(session)
        project = create_project(session, "概览验收项目", "隔离数据库中的项目说明")
        project.workspace_id = workspace_id
        sample = create_sample(session, project.project_id, "RNA 样本")
        sequence = save_fasta(session, sample.sample_id, ">record\nACGU")[0]
        project_id, sample_id, version_id = project.project_id, sample.sample_id, sequence["sequence_version_id"]

    queue = isolated_api()
    task_id = queue.enqueue({"kind": "sequence_stats", "sequence": "ACGU", "parameters": {}},
                            "project-overview-acceptance", project_id=project_id,
                            sample_id=sample_id, sequence_version_id=version_id, workspace_id=workspace_id)
    lease = queue.claim_next("overview-test-worker")
    assert lease and lease.task_id == task_id
    assert queue.finish(lease, TaskStatus.SUCCEEDED, run_analysis({"kind": "sequence_stats", "sequence": "ACGU"}))

    request = workspace_request(workspace_id)
    assert project_list(request)[0]["project_id"] == project_id
    assert sample_list(project_id, request)[0]["sample_id"] == sample_id
    assert task_list(request, project_id=project_id)[0]["task_id"] == task_id


def test_report_preview_save_history_reopen_and_integrity(isolated_api):
    with transaction(session_factory(database_engine())) as session:
        workspace_id = create_test_workspace(session)
        project = create_project(session, "报告验收项目")
        project.workspace_id = workspace_id
        sample = create_sample(session, project.project_id, "分析样本")
        version = save_fasta(session, sample.sample_id, ">rna\nACGU")[0]
        project_id, sample_id, version_id = project.project_id, sample.sample_id, version["sequence_version_id"]
    queue = isolated_api()
    task_id = queue.enqueue({"kind": "sequence_stats", "sequence": "ACGU", "parameters": {"mode": "test"}},
                            "analysis-report-acceptance", project_id=project_id,
                            sample_id=sample_id, sequence_version_id=version_id, workspace_id=workspace_id)
    lease = queue.claim_next("report-test-worker")
    assert lease and lease.task_id == task_id
    assert queue.finish(lease, TaskStatus.SUCCEEDED, run_analysis({"kind": "sequence_stats", "sequence": "ACGU"}))

    request = workspace_request(workspace_id)
    preview = report_preview(request, task_id=task_id)
    assert "RNA 序列统计" in preview["content"]
    assert "创建时间（数据库记录）：" in preview["content"]
    assert "Z" in preview["content"].split("创建时间（数据库记录）：", 1)[1].splitlines()[0]
    assert "算法计算结果" in preview["content"]
    assert "完整私有序列不会复制到报告" in preview["content"]
    saved = report_create(ReportRequest(task_id=task_id), request)
    assert saved["task_id"] == task_id
    assert saved["sha256"]
    assert "ACGU" not in saved["content"]
    history = report_list(request, project_id)
    assert len(history) == 1 and history[0]["report_id"] == saved["report_id"]
    reopened = report_get(saved["report_id"], request)
    assert reopened["content"] == saved["content"]
    assert reopened["sha256"] == saved["sha256"]

    pwm_payload = {"kind": "pwm_scan", "sequence": "ACGU",
        "pwm": [{"A": 1.0, "C": 0.0, "G": 0.0, "U": 0.0}],
        "parameters": {"threshold_bits": 0.0, "background": {"A": 0.25, "C": 0.25, "G": 0.25, "U": 0.25}}}
    pwm_task_id = queue.enqueue(pwm_payload, "analysis-report-user-pwm", project_id=project_id,
                                sample_id=sample_id, sequence_version_id=version_id, workspace_id=workspace_id)
    pwm_lease = queue.claim_next("report-test-worker")
    assert pwm_lease and pwm_lease.task_id == pwm_task_id
    assert queue.finish(pwm_lease, TaskStatus.SUCCEEDED, run_analysis(pwm_payload))
    pwm_report = report_preview(request, task_id=pwm_task_id)["content"]
    assert "用户提供矩阵" in pwm_report
    assert '"matrix"' in pwm_report and '"A": 1.0' in pwm_report
    assert "实验结合证据" in pwm_report
