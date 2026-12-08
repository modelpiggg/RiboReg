"""Anonymous visitor credentials and request security helpers."""
from __future__ import annotations

import hashlib
import os
import secrets
from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException, Request
from sqlalchemy import select

from riboreg_platform_core.infrastructure.models import Workspace, utcnow

COOKIE_NAME = "riboreg_visitor"
COOKIE_PATH = "/"


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def retention_days() -> int:
    try:
        return max(7, min(365, int(os.environ.get("RIBOREG_WORKSPACE_TTL_DAYS", "90"))))
    except ValueError:
        return 90


def resource_limit(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.environ.get(name, str(default)))
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


def max_file_bytes() -> int:
    return resource_limit("RIBOREG_MAX_FILE_BYTES", 25 * 1024 * 1024, 1 * 1024 * 1024, 25 * 1024 * 1024)


def workspace_storage_bytes() -> int:
    return resource_limit("RIBOREG_WORKSPACE_STORAGE_BYTES", 250 * 1024 * 1024,
                          25 * 1024 * 1024, 2 * 1024 * 1024 * 1024)


def max_projects() -> int:
    return resource_limit("RIBOREG_MAX_PROJECTS", 50, 1, 500)


def issue_workspace(session):
    raw_token = secrets.token_urlsafe(48)
    csrf_token = secrets.token_urlsafe(32)
    now = utcnow()
    workspace = Workspace(
        workspace_id=str(uuid4()), token_hash=digest(raw_token), csrf_hash=digest(csrf_token), csrf_token=csrf_token,
        is_legacy=False, created_at=now, last_seen_at=now,
        expires_at=now + timedelta(days=retention_days()),
    )
    session.add(workspace)
    session.flush()
    return workspace, raw_token, csrf_token


def current_workspace_id(request: Request) -> str:
    value = getattr(request.state, "workspace_id", None)
    if not value:
        raise HTTPException(status_code=401, detail="访客工作空间已失效，请刷新页面重新创建。")
    return value


def safe_cookie() -> bool:
    return os.environ.get("RIBOREG_COOKIE_SECURE", "").lower() in {"1", "true", "yes"} or os.environ.get("RIBOREG_ENV", "").lower() == "production"


def allowed_origins() -> set[str]:
    configured = os.environ.get("RIBOREG_PUBLIC_ORIGINS", "")
    result = {item.strip().rstrip("/") for item in configured.split(",") if item.strip()}
    if not result and os.environ.get("RIBOREG_ENV", "").lower() != "production":
        result = {"http://localhost:5173", "http://127.0.0.1:5173"}
    return result


def is_public_read(path: str, method: str) -> bool:
    if path == "/api/v1/healthz" and method == "GET":
        return True
    return method == "GET" and path in {
        "/api/v1/rbp/datasets", "/api/v1/reference-motifs", "/api/v1/rbp/evidence",
    } or (method == "GET" and path.startswith("/api/v1/rbp/evidence/"))
