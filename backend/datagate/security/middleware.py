"""Local-first API security guards: Host validation, CSRF header/token checks, security headers."""

import secrets
from pathlib import Path
from typing import Iterable, Set
from urllib.parse import urlparse

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
_LOCALHOST_HOSTS: Set[str] = {"127.0.0.1", "localhost", "testserver"}


class LocalTokenManager:
    """Manages an ephemeral per-session token stored only in memory and local user dir."""

    def __init__(self, state_dir: Path) -> None:
        self._state_dir = state_dir
        self._token = secrets.token_urlsafe(32)
        self._persist_token()

    def _persist_token(self) -> None:
        try:
            self._state_dir.mkdir(parents=True, exist_ok=True)
            token_file = self._state_dir / "local_session.token"
            token_file.write_text(self._token, encoding="utf-8")
        except OSError:
            # Non-fatal if running in an ephemeral or read-only test context
            pass

    @property
    def token(self) -> str:
        return self._token


def _extract_hostname(host_header: str) -> str:
    if not host_header:
        return ""
    host = host_header.strip().lower()
    if host.startswith("["):
        end = host.find("]")
        return host[: end + 1] if end != -1 else host
    return host.split(":", 1)[0]


def _is_origin_allowed(origin: str, allowed_origins: Iterable[str]) -> bool:
    if not origin:
        return True
    parsed = urlparse(origin.strip())
    normalized = f"{parsed.scheme}://{parsed.netloc}".lower()
    allowed_lower = {o.rstrip("/").lower() for o in allowed_origins}
    if normalized in allowed_lower:
        return True
    return parsed.hostname in _LOCALHOST_HOSTS and parsed.scheme in {"http", "https"}


class LocalSecurityMiddleware(BaseHTTPMiddleware):
    """Protects the local-only FastAPI service against DNS rebinding and cross-site requests."""

    def __init__(
        self,
        app,
        allowed_origins: Iterable[str],
        token_manager: LocalTokenManager,
        local_auth_enabled: bool = True,
    ) -> None:
        super().__init__(app)
        self.allowed_origins = list(allowed_origins)
        self.token_manager = token_manager
        self.local_auth_enabled = local_auth_enabled

    async def dispatch(self, request: Request, call_next):
        host_header = request.headers.get("host", "")
        hostname = _extract_hostname(host_header)
        if hostname and hostname not in _LOCALHOST_HOSTS:
            return JSONResponse(
                status_code=403,
                content={
                    "error": "forbidden_host",
                    "detail": (
                        "DataGate only accepts requests addressed to localhost/127.0.0.1 "
                        "to prevent DNS rebinding attacks."
                    ),
                },
            )

        origin = request.headers.get("origin")
        if origin and not _is_origin_allowed(origin, self.allowed_origins):
            return JSONResponse(
                status_code=403,
                content={
                    "error": "forbidden_origin",
                    "detail": "Cross-origin request rejected by local security policy.",
                },
            )

        if self.local_auth_enabled and request.method.upper() not in _SAFE_METHODS:
            req_marker = request.headers.get("x-datagate-request", "").strip()
            provided_token = request.headers.get("x-datagate-token", "").strip()
            auth_header = request.headers.get("authorization", "").strip()
            bearer = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""

            token_ok = (provided_token == self.token_manager.token) or (
                bearer == self.token_manager.token
            )
            # Require either the active local session token OR an explicit non-simple custom
            # request header (which browsers block across origins without CORS preflight approval).
            if not (token_ok or req_marker in {"web-ui", "cli", "1", "true"}):
                return JSONResponse(
                    status_code=401,
                    content={
                        "error": "local_auth_required",
                        "detail": (
                            "Missing local session authorization. Include X-DataGate-Token "
                            "or X-DataGate-Request header from an authorized localhost client."
                        ),
                    },
                )

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response
