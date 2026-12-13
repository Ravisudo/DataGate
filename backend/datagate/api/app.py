"""FastAPI application factory with security middleware, error handling, and SPA support."""

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from datagate import __version__
from datagate.api.deps import build_service_container
from datagate.api.routes import router as api_router
from datagate.config import AppConfig, get_app_config
from datagate.core.exceptions import (
    DataGateError,
    InvalidDatasetPathError,
    ReportGenerationError,
    ScanNotFoundError,
    SecurityValidationError,
    UnsupportedFormatError,
)
from datagate.security import LocalSecurityMiddleware, sanitize_log_value


def create_app(
    config: Optional[AppConfig] = None,
    db_path: Optional[Path] = None,
) -> FastAPI:
    cfg = config or get_app_config()
    container = build_service_container(config=cfg, db_path=db_path)

    app = FastAPI(
        title="DataGate API",
        description="Local-first AI Dataset Quality Intelligence Platform API",
        version=__version__,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )
    app.state.container = container

    # CORS restricted to configured localhost origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-DataGate-Token", "X-DataGate-Request"],
    )

    app.add_middleware(
        LocalSecurityMiddleware,
        allowed_origins=cfg.allowed_origins,
        token_manager=container.token_manager,
        local_auth_enabled=cfg.local_auth_enabled,
    )

    @app.exception_handler(InvalidDatasetPathError)
    async def handle_invalid_path(_req: Request, exc: InvalidDatasetPathError):
        return JSONResponse(status_code=400, content={"error": "invalid_dataset_path", "detail": str(exc)})

    @app.exception_handler(SecurityValidationError)
    async def handle_security_error(_req: Request, exc: SecurityValidationError):
        return JSONResponse(status_code=403, content={"error": "security_validation_failed", "detail": str(exc)})

    @app.exception_handler(ScanNotFoundError)
    async def handle_not_found(_req: Request, exc: ScanNotFoundError):
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": str(exc)})

    @app.exception_handler(UnsupportedFormatError)
    async def handle_unsupported_format(_req: Request, exc: UnsupportedFormatError):
        return JSONResponse(status_code=400, content={"error": "unsupported_format", "detail": str(exc)})

    @app.exception_handler(ReportGenerationError)
    async def handle_report_error(_req: Request, exc: ReportGenerationError):
        return JSONResponse(status_code=400, content={"error": "report_error", "detail": str(exc)})

    @app.exception_handler(DataGateError)
    async def handle_datagate_error(_req: Request, exc: DataGateError):
        return JSONResponse(status_code=400, content={"error": "datagate_error", "detail": str(exc)})

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_req: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_error",
                "detail": f"Unexpected server error: {sanitize_log_value(exc)}",
            },
        )

    app.include_router(api_router)

    # Optionally serve built frontend static assets if present (used by `datagate serve`)
    web_dist = cfg.project_root / "apps" / "web" / "dist"
    if web_dist.is_dir() and (web_dist / "index.html").is_file():
        assets_dir = web_dist / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="static_assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                return JSONResponse(status_code=404, content={"error": "not_found", "detail": "API endpoint not found."})
            target = (web_dist / full_path).resolve()
            if full_path and target.is_file() and target.is_relative_to(web_dist.resolve()):
                return FileResponse(str(target))
            return FileResponse(str(web_dist / "index.html"))

    return app


app = create_app()
