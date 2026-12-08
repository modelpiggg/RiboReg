from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path
import re
from uuid import uuid4
from sqlalchemy.orm import Session
from riboreg_platform_core.infrastructure.models import Artifact, LocalFilesystemStorage


def _safe_artifact_filename(filename: str) -> str:
    """Normalize uploaded names for Windows/POSIX paths and downloads."""
    name = Path(filename.replace("\\", "/")).name
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    name = "".join(char if char.isprintable() else "_" for char in name).strip(" .")[:180]
    if not name:
        return "artifact.bin"
    if re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)", name, re.IGNORECASE):
        name = f"_{name}"
    return name


def store_artifact(session: Session, data: bytes, filename: str, *, task_id: str | None = None,
                   project_id: str | None = None, sample_id: str | None = None,
                   workspace_id: str | None = None) -> Artifact:
    safe_name = _safe_artifact_filename(filename)
    artifact_id = str(uuid4())
    storage = LocalFilesystemStorage()
    key = f"{artifact_id}/{safe_name}"
    storage.put(key, data)
    item = Artifact(artifact_id=artifact_id, storage_key=key, original_name=safe_name,
                    media_type=mimetypes.guess_type(safe_name)[0] or "application/octet-stream",
                    size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), task_id=task_id,
                    project_id=project_id, sample_id=sample_id, workspace_id=workspace_id)
    try:
        session.add(item)
        session.flush()
    except Exception:
        storage.delete(key)
        raise
    return item
