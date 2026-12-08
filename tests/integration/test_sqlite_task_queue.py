from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import hashlib
import sqlite3

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from riboreg_platform_core.domain.task_state import TaskStatus
from riboreg_platform_core.infrastructure.database import backup_database, make_engine, restore_database
from riboreg_platform_core.infrastructure.models import AnalysisTask, Base, utcnow
from riboreg_platform_core.infrastructure.task_queue import SQLiteTaskQueue


def migrate(path):
    config = Config("alembic.ini")
    config.set_main_option("script_location", "migrations")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path.resolve().as_posix()}")
    command.upgrade(config, "head")


def test_alembic_upgrade_from_empty_file_and_schema(tmp_path):
    path = tmp_path / "empty.sqlite"
    migrate(path)


def test_workspace_migrations_preserve_parent_and_child_rows_with_foreign_keys_enabled(tmp_path):
    """0011/0012 must not rebuild referenced tables while SQLite cascades are on."""
    path = tmp_path / "legacy-0010-with-rows.sqlite"
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.executescript("""
            CREATE TABLE projects (project_id TEXT PRIMARY KEY, name TEXT NOT NULL);
            CREATE TABLE rna_samples (sample_id TEXT PRIMARY KEY, project_id TEXT NOT NULL
                REFERENCES projects(project_id) ON DELETE CASCADE);
            CREATE TABLE sequence_versions (sequence_version_id TEXT PRIMARY KEY, sample_id TEXT NOT NULL
                REFERENCES rna_samples(sample_id) ON DELETE CASCADE);
            CREATE TABLE analysis_tasks (task_id TEXT PRIMARY KEY, project_id TEXT
                REFERENCES projects(project_id) ON DELETE SET NULL, sample_id TEXT
                REFERENCES rna_samples(sample_id) ON DELETE SET NULL, sequence_version_id TEXT
                REFERENCES sequence_versions(sequence_version_id) ON DELETE SET NULL);
            CREATE TABLE analysis_results (result_id TEXT PRIMARY KEY, task_id TEXT NOT NULL
                REFERENCES analysis_tasks(task_id) ON DELETE CASCADE);
            CREATE TABLE artifacts (artifact_id TEXT PRIMARY KEY, storage_key TEXT NOT NULL);
            CREATE TABLE artifact_children (child_id TEXT PRIMARY KEY, artifact_id TEXT NOT NULL
                REFERENCES artifacts(artifact_id) ON DELETE CASCADE);
            CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY);
            INSERT INTO alembic_version VALUES ('0010_reference_motifs');
            INSERT INTO projects VALUES ('project-1', 'legacy project');
            INSERT INTO rna_samples VALUES ('sample-1', 'project-1');
            INSERT INTO sequence_versions VALUES ('sequence-1', 'sample-1');
            INSERT INTO analysis_tasks VALUES ('task-1', 'project-1', 'sample-1', 'sequence-1');
            INSERT INTO analysis_results VALUES ('result-1', 'task-1');
            INSERT INTO artifacts VALUES ('artifact-1', 'legacy/artifact-1');
            INSERT INTO artifact_children VALUES ('artifact-child-1', 'artifact-1');
        """)
        connection.commit()
        before = {
            table: [row[0] for row in connection.execute(f'SELECT {column} FROM "{table}" ORDER BY {column}')]
            for table, column in (("projects", "project_id"), ("rna_samples", "sample_id"),
                                  ("sequence_versions", "sequence_version_id"), ("analysis_tasks", "task_id"),
                                  ("analysis_results", "result_id"), ("artifacts", "artifact_id"),
                                  ("artifact_children", "child_id"))
        }
    finally:
        connection.close()


    migrate(path)

    connection = sqlite3.connect(path)
    try:
        after = {
            table: [row[0] for row in connection.execute(f'SELECT {column} FROM "{table}" ORDER BY {column}')]
            for table, column in (("projects", "project_id"), ("rna_samples", "sample_id"),
                                  ("sequence_versions", "sequence_version_id"), ("analysis_tasks", "task_id"),
                                  ("analysis_results", "result_id"), ("artifacts", "artifact_id"),
                                  ("artifact_children", "child_id"))
        }
        assert after == before
        legacy_owner = connection.execute("SELECT workspace_id FROM projects WHERE project_id='project-1'").fetchone()[0]
        assert legacy_owner
        assert connection.execute("SELECT workspace_id FROM analysis_tasks WHERE task_id='task-1'").fetchone()[0] == legacy_owner
        assert connection.execute("SELECT workspace_id FROM artifacts WHERE artifact_id='artifact-1'").fetchone()[0] == legacy_owner
        csrf_token, csrf_hash = connection.execute(
            "SELECT csrf_token, csrf_hash FROM workspaces WHERE workspace_id=?", (legacy_owner,)
        ).fetchone()
        assert csrf_token and hashlib.sha256(csrf_token.encode()).hexdigest() == csrf_hash
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        connection.close()


def test_new_workspace_has_valid_csrf_pair_and_can_own_project_and_task(tmp_path):
    path = tmp_path / "workspace-issue.sqlite"
    migrate(path)
    engine = make_engine(path)
    from riboreg_api.workspace_security import digest, issue_workspace
    from riboreg_platform_core.infrastructure.models import Project

    with sessionmaker(engine).begin() as session:
        workspace, raw_token, csrf_token = issue_workspace(session)
        workspace_id = workspace.workspace_id
        session.add(Project(project_id="owned-project", name="owned", workspace_id=workspace_id))
        assert workspace.token_hash == digest(raw_token)
        assert workspace.csrf_token == csrf_token
        assert workspace.csrf_hash == digest(csrf_token)

    queue = SQLiteTaskQueue(engine)
    task_id = queue.enqueue({"kind": "sequence_stats", "sequence": "ACGU"},
                            "workspace-owner-task", project_id="owned-project", workspace_id=workspace_id)
    with sessionmaker(engine)() as session:
        assert session.get(AnalysisTask, task_id).workspace_id == workspace_id
        assert session.get(Project, "owned-project").workspace_id == workspace_id
    engine.dispose()


def test_guest_workspace_migration_refuses_unsafe_downgrade(tmp_path):
    path = tmp_path / "migration.sqlite"
    migrate(path)
    config = Config("alembic.ini")
    config.set_main_option("script_location", "migrations")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path.resolve().as_posix()}")
    with pytest.raises(RuntimeError, match="forward-only"):
        command.downgrade(config, "base")
    command.upgrade(config, "head")
    engine = make_engine(path)
    assert set(Base.metadata.tables).issubset(set(__import__("sqlalchemy").inspect(engine).get_table_names()))
    engine.dispose()
    migrate(path)
    connection = sqlite3.connect(path)
    try:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == "0013_task_error_message"
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        connection.close()


def test_queue_idempotency_claim_and_result_survive_reopen(tmp_path):
    path = tmp_path / "persistent.sqlite"
    engine = make_engine(path)
    queue = SQLiteTaskQueue(engine)
    first = queue.enqueue({"kind": "sequence_stats", "sequence": "ACGU"}, "stable-key-001")
    assert queue.enqueue({"kind": "sequence_stats", "sequence": "ACGU"}, "stable-key-001") == first
    lease = queue.claim_next("worker-local")
    assert lease and lease.task_id == first and lease.generation == 1
    assert queue.heartbeat(lease)
    assert queue.finish(lease, TaskStatus.SUCCEEDED, {"length": 4})
    engine.dispose()

    reopened = make_engine(path)
    task = SQLiteTaskQueue(reopened).get_task(first)
    assert task == {"task_id": first, "status": "Succeeded", "attempts": 1,
                    "error_code": None, "error_message": None,
                    "result": {"length": 4}, "generation": 1,
                    "provenance": {"sequence_version_id": None,
                                   "algorithm": {"name": "sequence_stats", "version": "0.1.0", "tool_version": None,
                                                  "parameters": {}},
                                   "source": None}}
    reopened.dispose()


def test_failure_detail_survives_database_reopen(tmp_path):
    path = tmp_path / "failure-detail.sqlite"
    engine = make_engine(path)
    queue = SQLiteTaskQueue(engine)
    task_id = queue.enqueue({"kind": "pwm_scan", "sequence": "ACG"}, "failure-detail-key")
    lease = queue.claim_next("worker-test")
    assert lease and lease.task_id == task_id
    assert queue.fail_or_retry(lease, "ValueError", retryable=False,
                               error_message="PWM 必须为非空的 A/C/G/U 概率列。") == TaskStatus.FAILED
    engine.dispose()

    reopened_engine = make_engine(path)
    persisted = SQLiteTaskQueue(reopened_engine).get_task(task_id)
    assert persisted["status"] == "Failed"
    assert persisted["error_code"] == "ValueError"
    assert persisted["error_message"] == "PWM 必须为非空的 A/C/G/U 概率列。"
    reopened_engine.dispose()


def test_atomic_competing_claims_only_one_wins(tmp_path):
    path = tmp_path / "race.sqlite"
    queue = SQLiteTaskQueue(make_engine(path))
    task_id = queue.enqueue({"kind": "sequence_stats", "sequence": "ACGU"}, "race-key-001")
    engines = [make_engine(path), make_engine(path)]
    queues = [SQLiteTaskQueue(engine) for engine in engines]
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda i: queues[i].claim_next(f"worker-{i}"), range(2)))
    winners = [claim for claim in claims if claim]
    assert len(winners) == 1
    assert winners[0].task_id == task_id
    assert queue.get_task(task_id)["status"] == "Running"
    for engine in engines:
        engine.dispose()


def test_retry_cancellation_lease_recovery_and_fencing(tmp_path):
    path = tmp_path / "recovery.sqlite"
    engine = make_engine(path)
    queue = SQLiteTaskQueue(engine)
    task_id = queue.enqueue({"kind": "sequence_stats", "sequence": "ACGU"}, "retry-key-001", max_attempts=3)
    lease1 = queue.claim_next("worker-1")
    assert queue.fail_or_retry(lease1, "temporary", retryable=True, delay_seconds=0) == TaskStatus.RETRYING
    lease2 = queue.claim_next("worker-2")
    assert lease2.generation == lease1.generation + 1
    assert queue.finish(lease1, TaskStatus.SUCCEEDED, {"stale": True}) is False

    # Simulate process death by expiring its lease in the real on-disk database.
    with sessionmaker(engine).begin() as session:
        row = session.get(AnalysisTask, task_id)
        row.lease_expires_at = utcnow() - timedelta(seconds=1)
    assert queue.recover_expired(retry_delay_seconds=0) == 1
    assert queue.heartbeat(lease2) is False
    lease3 = queue.claim_next("worker-3")
    assert lease3.generation > lease2.generation
    assert queue.request_cancel(task_id) == "Running"
    assert queue.cancellation_requested(lease3)
    assert queue.finish(lease3, TaskStatus.CANCELLED)
    assert queue.get_task(task_id)["status"] == "Cancelled"
    engine.dispose()


def test_backup_and_restore_database_file(tmp_path):
    source = tmp_path / "source.sqlite"
    backup = tmp_path / "backup.sqlite"
    restored = tmp_path / "restored.sqlite"
    engine = make_engine(source)
    queue = SQLiteTaskQueue(engine)
    task_id = queue.enqueue({"kind": "vienna_mfe", "sequence": "GGGAAACCC"}, "backup-key-001")
    backup_database(engine, backup)
    engine.dispose()
    restore_database(backup, restored)
    restored_engine = make_engine(restored)
    assert SQLiteTaskQueue(restored_engine).get_task(task_id)["status"] == "Queued"
    restored_engine.dispose()
