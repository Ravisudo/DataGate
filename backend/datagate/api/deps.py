"""FastAPI dependency container managing shared DB, security token, and services."""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from fastapi import Request

from datagate.config import AppConfig, get_app_config
from datagate.security import LocalTokenManager
from datagate.services import (
    ComparisonService,
    DashboardService,
    DatasetService,
    ReportService,
    ScanService,
    SettingsService,
)
from datagate.storage import DatabaseManager


@dataclass
class ServiceContainer:
    config: AppConfig
    db: DatabaseManager
    token_manager: LocalTokenManager
    scan_service: ScanService
    comparison_service: ComparisonService
    report_service: ReportService
    settings_service: SettingsService
    dataset_service: DatasetService
    dashboard_service: DashboardService


def build_service_container(
    config: Optional[AppConfig] = None,
    db_path: Optional[Path] = None,
) -> ServiceContainer:
    cfg = config or get_app_config()
    cfg.apply_image_safety_limits()
    resolved_db = db_path if db_path is not None else cfg.resolved_db_path
    db = DatabaseManager(resolved_db)
    state_dir = (
        resolved_db.parent if str(resolved_db) != ":memory:" else (cfg.project_root / ".datagate")
    )
    token_manager = LocalTokenManager(state_dir=state_dir)

    return ServiceContainer(
        config=cfg,
        db=db,
        token_manager=token_manager,
        scan_service=ScanService(db),
        comparison_service=ComparisonService(db),
        report_service=ReportService(db),
        settings_service=SettingsService(db),
        dataset_service=DatasetService(db),
        dashboard_service=DashboardService(db),
    )


def get_container(request: Request) -> ServiceContainer:
    return request.app.state.container
