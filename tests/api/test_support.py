"""Synchronous test facade over HTTPX ASGITransport.

Starlette TestClient starts an AnyIO blocking portal and a loopback socket pair.
That setup hangs in some Windows restricted-runner environments before the app
lifespan begins. ASGITransport exercises the same ASGI app, middleware, routes,
cookie handling and response serialization without binding an HTTP server
socket. Python's event loop still uses a local self-pipe; hosts that deny that
socketpair can block before the ASGI request and need the real HTTP CI path.
Real Uvicorn/HTTP coverage remains a separate integration check.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

import httpx
from starlette.requests import Request


def _run_sync(coro: Any) -> Any:
    # A selector loop uses native socketpair on Windows. This avoids the
    # restricted Proactor fallback path that blocks in socket.accept while
    # preserving actual ASGI request execution.
    loop_factory = asyncio.SelectorEventLoop if os.name == "nt" else None
    with asyncio.Runner(loop_factory=loop_factory) as runner:
        return runner.run(coro)


def request_for_workspace(workspace_id: str, *, method: str = "GET", path: str = "/") -> Request:
    """Build a Starlette Request for direct route-function tests.

    The workspace id is explicit so direct calls exercise the same ownership
    checks as middleware-populated requests without bypassing those checks.
    """
    raw_path = path.encode("ascii")
    scope: dict[str, Any] = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": raw_path,
        "query_string": b"",
        "root_path": "",
        "headers": [],
        "client": ("testclient", 1234),
        "server": ("testserver", 80),
        "state": {"workspace_id": workspace_id},
    }
    return Request(scope)


class VisitorTestClient:
    """Browser-like sync facade that bootstraps a cookie-backed guest workspace."""

    def __init__(
        self,
        app: Any,
        *,
        base_url: str = "http://testserver",
        cookies: httpx.Cookies | None = None,
    ) -> None:
        self.app = app
        self.base_url = base_url
        self.cookies = httpx.Cookies(cookies) if cookies is not None else httpx.Cookies()
        self.csrf_token = ""
        self.workspace_id = ""

    def __enter__(self) -> "VisitorTestClient":
        if os.environ.get("RIBOREG_AUTO_MIGRATE", "").lower() in {"1", "true", "yes"}:
            from riboreg_api.main import migrate_database

            migrate_database()
        response = self.get("/api/v1/visitor/session")
        assert response.status_code == 200
        session = response.json()
        self.csrf_token = session["csrf_token"]
        self.workspace_id = session["workspace_id"]
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        headers = dict(kwargs.pop("headers", {}) or {})
        if method.upper() not in {"GET", "HEAD", "OPTIONS"} and self.csrf_token:
            headers.setdefault("X-CSRF-Token", self.csrf_token)

        async def send() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url=self.base_url,
                cookies=self.cookies,
                follow_redirects=True,
            ) as client:
                response = await client.request(method, url, headers=headers, **kwargs)
                self.cookies.update(client.cookies)
                return response

        return _run_sync(send())

    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("POST", url, **kwargs)
