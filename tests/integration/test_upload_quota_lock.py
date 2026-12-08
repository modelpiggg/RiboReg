from concurrent.futures import ThreadPoolExecutor
import hashlib
import time
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from riboreg_platform_core.infrastructure.database import immediate_transaction, make_engine
from riboreg_platform_core.infrastructure.models import Artifact, Base, Workspace, utcnow


def test_parallel_quota_reservations_serialize_before_workspace_storage_limit(tmp_path):
    engine = make_engine(tmp_path / "quota.sqlite3")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine, expire_on_commit=False)
    workspace_id = str(uuid4())
    now = utcnow()
    with sessions.begin() as session:
        session.add(Workspace(workspace_id=workspace_id, token_hash="token-hash", csrf_hash="csrf-hash",
                              csrf_token="csrf", is_legacy=False, created_at=now,
                              last_seen_at=now, expires_at=now))

    def reserve(name: str) -> bool:
        data = name.encode()
        with immediate_transaction(sessions) as session:
            used = session.scalar(select(func.coalesce(func.sum(Artifact.size_bytes), 0)).where(
                Artifact.workspace_id == workspace_id)) or 0
            if used + 6 > 10:
                return False
            time.sleep(0.05)
            session.add(Artifact(artifact_id=str(uuid4()), workspace_id=workspace_id,
                                 storage_key=f"test/{name}", original_name=name,
                                 media_type="text/plain", size_bytes=6,
                                 sha256=hashlib.sha256(data).hexdigest()))
            return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        accepted = list(pool.map(reserve, ["one", "two"]))
    with sessions() as session:
        total = session.scalar(select(func.coalesce(func.sum(Artifact.size_bytes), 0)).where(
            Artifact.workspace_id == workspace_id))
    engine.dispose()
    assert sum(accepted) == 1
    assert total == 6
