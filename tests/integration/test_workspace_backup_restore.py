import hashlib
import sqlite3
from uuid import uuid4

from sqlalchemy.orm import Session

from scripts.backup_workspace import create_workspace_backup, restore_workspace_backup
from riboreg_platform_core.infrastructure.database import make_engine
from riboreg_platform_core.infrastructure.models import Artifact, Base, LocalFilesystemStorage, Workspace, utcnow


def test_backup_and_restore_include_verified_artifact_files(monkeypatch, tmp_path):
    db_path = tmp_path / "source" / "riboreg.db"
    db_path.parent.mkdir()
    monkeypatch.setenv("RIBOREG_DATABASE_PATH", str(db_path))
    engine = make_engine(db_path)
    Base.metadata.create_all(engine)
    now = utcnow()
    workspace_id = str(uuid4())
    artifact_id = str(uuid4())
    body = "RNA <测试> artifact\n".encode()
    key = f"{artifact_id}/report.txt"
    with Session(engine) as session:
        session.add(Workspace(workspace_id=workspace_id, token_hash="token-hash", csrf_hash="csrf-hash",
                              csrf_token="csrf", is_legacy=False, created_at=now, last_seen_at=now,
                              expires_at=now))
        session.flush()
        session.add(Artifact(artifact_id=artifact_id, workspace_id=workspace_id, storage_key=key,
                             original_name="report.txt", media_type="text/plain", size_bytes=len(body),
                             sha256=hashlib.sha256(body).hexdigest()))
        session.commit()
    LocalFilesystemStorage().put(key, body)
    engine.dispose()
    version_conn = sqlite3.connect(db_path)
    version_conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)")
    version_conn.execute("INSERT INTO alembic_version(version_num) VALUES ('0012_workspace_csrf_token')")
    version_conn.commit()
    version_conn.close()

    backup_dir = tmp_path / "backup-new"
    manifest = create_workspace_backup(db_path, backup_dir)
    assert manifest["artifact_count"] == 1
    assert manifest["integrity_check"] == "ok"
    restore_dir = tmp_path / "restore-new"
    restored = restore_workspace_backup(backup_dir, restore_dir)
    assert restored["integrity_check"] == "ok"
    assert restored["foreign_key_violations"] == 0
    assert restored["artifact_files_verified"] == 1
    assert LocalFilesystemStorage(root=restore_dir / "artifacts").get(key) == body

    conn = sqlite3.connect(f"file:{(restore_dir / 'riboreg.db').as_posix()}?mode=ro", uri=True)
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()
