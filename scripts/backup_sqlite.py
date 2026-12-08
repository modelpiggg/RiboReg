"""Create a consistent SQLite backup (including committed WAL state) via SQLite Backup API."""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path


def backup(source_path: Path, destination: Path) -> dict[str, object]:
    source_path = source_path.resolve()
    destination = destination.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True, timeout=30)
    target = sqlite3.connect(destination, timeout=30)
    try:
        source.backup(target, pages=256, sleep=0.05)
        integrity = target.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_keys = target.execute("PRAGMA foreign_key_check").fetchall()
        if integrity != "ok" or foreign_keys:
            raise sqlite3.DatabaseError(f"backup validation failed: integrity={integrity}, foreign_key_issues={len(foreign_keys)}")
    finally:
        target.close()
        source.close()
    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    return {"source": str(source_path), "destination": str(destination), "created_at": datetime.now(timezone.utc).isoformat(),
            "size_bytes": destination.stat().st_size, "sha256": digest, "integrity_check": "ok", "foreign_key_issues": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path, help="Use {timestamp} in the filename to create dated backups")
    parser.add_argument("--retain-days", type=int, default=14)
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = Path(str(args.destination).replace("{timestamp}", stamp))
    print(json.dumps(backup(args.source, destination), indent=2))
    if args.retain_days > 0 and "{timestamp}" in str(args.destination):
        cutoff = datetime.now(timezone.utc).timestamp() - args.retain_days * 86400
        for old in destination.parent.glob("riboreg-backup-*.sqlite3"):
            if old != destination and old.stat().st_mtime < cutoff:
                old.unlink()
