"""Explicit production migration command with a verified SQLite pre-migration backup."""
from __future__ import annotations

import argparse
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def backup_before_migration(source: Path) -> Path | None:
    if not source.exists():
        return None
    destination_dir = Path(os.environ.get("RIBOREG_BACKUP_DIR", str(source.parent / "backups"))).resolve()
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / f"riboreg-pre-migration-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.sqlite3"
    source_conn = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True, timeout=30)
    target_conn = sqlite3.connect(destination, timeout=30)
    try:
        source_conn.backup(target_conn, pages=256, sleep=0.05)
        if target_conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise sqlite3.DatabaseError("Pre-migration backup integrity_check failed.")
        if target_conn.execute("PRAGMA foreign_key_check").fetchall():
            raise sqlite3.DatabaseError("Pre-migration backup has foreign key violations.")
    finally:
        target_conn.close(); source_conn.close()
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path, help="Exact SQLite file to migrate")
    parser.add_argument("--yes", action="store_true", help="Confirm the explicit schema migration")
    args = parser.parse_args()
    if not args.yes:
        parser.error("No database was changed. Review the target and rerun with --yes.")
    database = args.database.resolve()
    if not database.is_absolute():
        parser.error("The database path must be absolute.")
    os.umask(0o077)
    os.environ["RIBOREG_DATABASE_PATH"] = str(database)
    backup_path = backup_before_migration(database)
    from riboreg_api.main import migrate_database
    migrate_database()
    print(f"Migrated database: {database}")
    print(f"Pre-migration backup: {backup_path if backup_path else 'not needed for a new database'}")
