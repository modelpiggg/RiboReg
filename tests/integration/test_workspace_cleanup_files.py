from datetime import timedelta
import hashlib
import os
from pathlib import Path
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from scripts.cleanup_workspaces import cleanup
from riboreg_platform_core.infrastructure.database import make_engine
from riboreg_platform_core.infrastructure.models import AnalysisTask, Artifact, Base, Workspace, utcnow


def test_workspace_cleanup_is_dry_run_safe_preserves_active_and_removes_old_orphans(monkeypatch, tmp_path):
    db_path = tmp_path / "cleanup.sqlite3"
    monkeypatch.setenv("RIBOREG_DATABASE_PATH", str(db_path))
    engine = make_engine(db_path)
    Base.metadata.create_all(engine)
    storage_root = tmp_path / "artifacts"
    now = utcnow()
    removed_id, active_id, current_id = (str(uuid4()) for _ in range(3))

    def workspace(workspace_id: str, expires_at):
        return Workspace(workspace_id=workspace_id, token_hash=f"token-{workspace_id}",
                         csrf_hash=f"csrf-{workspace_id}", csrf_token="csrf",
                         is_legacy=False, created_at=now, last_seen_at=now, expires_at=expires_at)

    rows = []
    files = {}
    for owner, label in ((removed_id, "remove"), (active_id, "active"), (current_id, "current")):
        artifact_id = str(uuid4())
        key = f"{artifact_id}/{label}.txt"
        body = label.encode()
        path = storage_root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        files[owner] = path
        rows.append(Artifact(artifact_id=artifact_id, workspace_id=owner, storage_key=key,
                             original_name=f"{label}.txt", media_type="text/plain", size_bytes=len(body),
                             sha256=hashlib.sha256(body).hexdigest()))
    orphan = storage_root / "orphan" / "stale.txt"
    orphan.parent.mkdir(parents=True, exist_ok=True)
    orphan.write_bytes(b"orphan")
    old = now.timestamp() - 7200
    os.utime(orphan, (old, old))

    with Session(engine) as session:
        session.add_all([workspace(removed_id, now - timedelta(days=1)),
                         workspace(active_id, now - timedelta(days=1)),
                         workspace(current_id, now + timedelta(days=10))])
        session.flush()
        session.add_all(rows)
        session.add(AnalysisTask(task_id=str(uuid4()), idempotency_key="cleanup-running-task",
                                 workspace_id=active_id, status="Running", payload={}, attempts=1,
                                 max_attempts=3, available_at=now, lease_generation=1,
                                 created_at=now, updated_at=now))
        session.commit()
    engine.dispose()

    dry = cleanup(apply=False, orphan_grace_hours=1)
    assert dry["expired_workspaces"] == 1 and dry["skipped_active"] == 1
    assert files[removed_id].exists() and orphan.exists()

    applied = cleanup(apply=True, orphan_grace_hours=1)
    assert applied["expired_workspaces"] == 1 and applied["skipped_active"] == 1
    assert applied["orphan_files_deleted"] == 1
    assert not files[removed_id].exists() and not orphan.exists()
    assert files[active_id].exists() and files[current_id].exists()

    check = make_engine(db_path)
    with Session(check) as session:
        remaining = set(session.scalars(select(Workspace.workspace_id)))
        active_count = session.scalar(select(func.count()).select_from(AnalysisTask).where(
            AnalysisTask.workspace_id == active_id, AnalysisTask.status == "Running"))
        assert remaining == {active_id, current_id}
        assert active_count == 1
    with check.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA integrity_check").scalar_one() == "ok"
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
    check.dispose()
