"""Back up/restore a SQLite database with the Artifact files referenced by it."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _safe_target(root: Path, key: str) -> Path:
    relative = PurePosixPath(key)
    if relative.is_absolute() or not relative.parts or any(part in {"", ".", ".."} for part in relative.parts):
        raise ValueError("Artifact storage key is not a safe relative path.")
    target = (root / Path(*relative.parts)).resolve()
    if target == root.resolve() or root.resolve() not in target.parents:
        raise ValueError("Artifact storage key escapes its configured root.")
    return target


def _validate_db(path: Path) -> tuple[str, int]:
    conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=30)
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk_count = len(conn.execute("PRAGMA foreign_key_check").fetchall())
        if integrity != "ok" or fk_count:
            raise sqlite3.DatabaseError(f"database validation failed: integrity={integrity}, foreign_key_issues={fk_count}")
        version = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
        return version, fk_count
    finally:
        conn.close()


def create_workspace_backup(database: Path, destination: Path, artifact_root: Path | None = None) -> dict[str, object]:
    database, destination = database.resolve(), destination.resolve()
    artifact_root = (artifact_root or database.parent / "artifacts").resolve()
    if destination.exists():
        raise FileExistsError(f"backup destination already exists: {destination}")
    destination.mkdir(parents=True, exist_ok=False)
    db_copy = destination / "database.sqlite3"
    source = sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True, timeout=30)
    target = sqlite3.connect(db_copy, timeout=30)
    try:
        source.backup(target, pages=256, sleep=0.05)
        target.commit()
        rows = target.execute("SELECT storage_key, sha256, size_bytes FROM artifacts ORDER BY artifact_id").fetchall()
        version = target.execute("SELECT version_num FROM alembic_version").fetchone()[0]
        integrity = target.execute("PRAGMA integrity_check").fetchone()[0]
        fk_count = len(target.execute("PRAGMA foreign_key_check").fetchall())
        if integrity != "ok" or fk_count:
            raise sqlite3.DatabaseError("backup database failed integrity/foreign-key validation")
    finally:
        target.close()
        source.close()

    backed_artifacts = []
    copy_root = destination / "artifacts"
    for key, expected_hash, expected_size in rows:
        src = _safe_target(artifact_root, key)
        dst = _safe_target(copy_root, key)
        if not src.is_file() or src.is_symlink():
            raise FileNotFoundError(f"referenced Artifact file is missing or unsafe: {key}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        actual_hash = _sha256(dst)
        if actual_hash != expected_hash or dst.stat().st_size != expected_size:
            raise OSError(f"Artifact integrity mismatch while backing up: {key}")
        backed_artifacts.append({"storage_key": key, "size_bytes": expected_size, "sha256": actual_hash})

    manifest = {
        "format": "riboreg-workspace-backup-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_database": str(database),
        "database_version": version,
        "database_file": "database.sqlite3",
        "database_size_bytes": db_copy.stat().st_size,
        "database_sha256": _sha256(db_copy),
        "integrity_check": integrity,
        "foreign_key_violations": fk_count,
        "artifact_count": len(backed_artifacts),
        "artifacts": backed_artifacts,
    }
    (destination / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    checksum_items = {"database.sqlite3": {"sha256": manifest["database_sha256"], "size_bytes": manifest["database_size_bytes"]}}
    checksum_items.update({f"artifacts/{item['storage_key']}": {"sha256": item["sha256"], "size_bytes": item["size_bytes"]} for item in backed_artifacts})
    (destination / "checksums.json").write_text(json.dumps(checksum_items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def restore_workspace_backup(backup_dir: Path, destination: Path) -> dict[str, object]:
    backup_dir, destination = backup_dir.resolve(), destination.resolve()
    if destination.exists():
        raise FileExistsError(f"restore destination already exists: {destination}")
    manifest = json.loads((backup_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("format") != "riboreg-workspace-backup-v1":
        raise ValueError("unrecognized RiboReg backup manifest")
    source_db = backup_dir / str(manifest["database_file"])
    if _sha256(source_db) != manifest.get("database_sha256"):
        raise OSError("backup database SHA-256 mismatch")
    destination.mkdir(parents=True, exist_ok=False)
    restored_db = destination / "riboreg.db"
    source = sqlite3.connect(f"file:{source_db.as_posix()}?mode=ro", uri=True, timeout=30)
    target = sqlite3.connect(restored_db, timeout=30)
    try:
        source.backup(target, pages=256, sleep=0.05)
        target.commit()
    finally:
        target.close()
        source.close()
    copied = 0
    src_root = backup_dir / "artifacts"
    dst_root = destination / "artifacts"
    for item in manifest.get("artifacts", []):
        key = str(item["storage_key"])
        src = _safe_target(src_root, key)
        dst = _safe_target(dst_root, key)
        if not src.is_file() or src.is_symlink() or _sha256(src) != item["sha256"]:
            raise OSError(f"backup Artifact is missing or hash-mismatched: {key}")
        if src.stat().st_size != item["size_bytes"]:
            raise OSError(f"backup Artifact size mismatch: {key}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        copied += 1
    version, fk_count = _validate_db(restored_db)
    if version != manifest["database_version"] or copied != manifest["artifact_count"]:
        raise sqlite3.DatabaseError("restored database version or Artifact count differs from manifest")
    # Every Artifact row in the restored DB must resolve to a byte-verified file.
    conn = sqlite3.connect(f"file:{restored_db.as_posix()}?mode=ro", uri=True)
    try:
        rows = conn.execute("SELECT storage_key, sha256, size_bytes FROM artifacts").fetchall()
    finally:
        conn.close()
    for key, expected_hash, expected_size in rows:
        path = _safe_target(dst_root, key)
        if not path.is_file() or path.stat().st_size != expected_size or _sha256(path) != expected_hash:
            raise OSError(f"restored Artifact failed verification: {key}")
    return {"destination": str(destination), "database_version": version,
            "integrity_check": "ok", "foreign_key_violations": fk_count,
            "artifact_count": copied, "artifact_files_verified": len(rows)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    backup = sub.add_parser("backup")
    backup.add_argument("database", type=Path)
    backup.add_argument("destination", type=Path)
    backup.add_argument("--artifact-root", type=Path)
    restore = sub.add_parser("restore")
    restore.add_argument("backup_dir", type=Path)
    restore.add_argument("destination", type=Path)
    args = parser.parse_args()
    result = (create_workspace_backup(args.database, args.destination, args.artifact_root)
              if args.command == "backup" else restore_workspace_backup(args.backup_dir, args.destination))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
