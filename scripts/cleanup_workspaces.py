"""Expire inactive guest workspaces; dry-run unless --apply is supplied."""
from __future__ import annotations

import argparse
import logging
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from riboreg_platform_core.infrastructure.database import immediate_transaction, make_engine, session_factory
from riboreg_platform_core.infrastructure.models import AnalysisTask, Artifact, LocalFilesystemStorage, Workspace


def cleanup(apply: bool = False, orphan_grace_hours: int = 24) -> dict[str, int]:
    if orphan_grace_hours < 1:
        raise ValueError("orphan_grace_hours must be at least 1")
    engine = make_engine()
    sessions = session_factory(engine)
    now = datetime.utcnow()
    removed = skipped = file_delete_failures = orphan_files = orphan_bytes = orphan_files_deleted = 0
    with sessions() as session:
        candidate_ids = list(session.scalars(select(Workspace.workspace_id).where(
            Workspace.is_legacy.is_(False), Workspace.expires_at <= now).order_by(Workspace.expires_at)))
    storage = LocalFilesystemStorage()
    for workspace_id in candidate_ids:
        with sessions() as session:
            workspace = session.get(Workspace, workspace_id)
            if not workspace:
                continue
            active = session.scalar(select(AnalysisTask.task_id).where(
                AnalysisTask.workspace_id == workspace_id,
                AnalysisTask.status.in_(["Queued", "Retrying", "Running"])).limit(1))
            keys = list(session.scalars(select(Artifact.storage_key).where(Artifact.workspace_id == workspace_id)))
        if active:
            skipped += 1
            logging.info("skip expired workspace with active task: %s", workspace_id)
            continue
        if not apply:
            removed += 1
            logging.info("would remove expired workspace %s and %d artifact files", workspace_id, len(keys))
            continue
        failed = False
        for key in keys:
            try:
                storage.delete(key)  # Missing files are safe: cleanup is idempotent.
            except OSError:
                failed = True
                logging.exception("artifact cleanup failed for workspace %s", workspace_id)
        if failed:
            file_delete_failures += 1
            continue
        # Recheck before deleting the owning rows. A new active task protects the workspace.
        with immediate_transaction(sessions) as session:
            workspace = session.get(Workspace, workspace_id)
            if not workspace or workspace.is_legacy or workspace.expires_at > datetime.utcnow():
                continue
            active = session.scalar(select(AnalysisTask.task_id).where(
                AnalysisTask.workspace_id == workspace_id,
                AnalysisTask.status.in_(["Queued", "Retrying", "Running"])).limit(1))
            if active:
                skipped += 1
                continue
            session.delete(workspace)
            removed += 1
            logging.info("removed expired workspace %s (%d artifact records)", workspace_id, len(keys))

    # Reconcile abandoned files only after a grace period and only when no DB row references them.
    with sessions() as session:
        referenced = set(session.scalars(select(Artifact.storage_key)))
    cutoff = datetime.now().timestamp() - orphan_grace_hours * 3600
    if storage.root.exists():
        for path in storage.root.rglob("*"):
            if path.is_symlink() or not path.is_file():
                continue
            key = path.relative_to(storage.root).as_posix()
            if key in referenced or path.stat().st_mtime > cutoff:
                continue
            orphan_files += 1
            orphan_bytes += path.stat().st_size
            if apply:
                try:
                    path.unlink()
                    orphan_files_deleted += 1
                    logging.info("removed unreferenced artifact file after grace period")
                except OSError:
                    file_delete_failures += 1
                    logging.exception("orphan artifact cleanup failed")
    engine.dispose()
    return {"expired_workspaces": removed, "skipped_active": skipped,
            "artifact_delete_failures": file_delete_failures, "orphan_files_found": orphan_files,
            "orphan_bytes_found": orphan_bytes, "orphan_files_deleted": orphan_files_deleted,
            "applied": int(apply)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="actually remove expired workspace records")
    parser.add_argument("--orphan-grace-hours", type=int, default=24,
                        help="only remove unreferenced artifact files older than this (default: 24h)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(cleanup(args.apply, args.orphan_grace_hours))
