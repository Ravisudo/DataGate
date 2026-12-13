"""Persisted user application settings backed by SQLite."""

from pathlib import Path
from typing import Any, Dict

from sqlalchemy import select

from datagate import __version__
from datagate.config import get_app_config
from datagate.core.enums import DatasetFormat
from datagate.core.exceptions import SecurityValidationError
from datagate.models import ApplicationSetting
from datagate.schemas import SettingsPayload
from datagate.security.paths import contains_traversal_segment
from datagate.storage import DatabaseManager


class SettingsService:
    """Reads and writes persisted DataGate settings cleanly."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def default_dict(self) -> Dict[str, Any]:
        cfg = get_app_config()
        return {
            "default_workers": cfg.default_workers,
            "default_phash_threshold": cfg.default_phash_threshold,
            "default_blur_threshold": cfg.default_blur_threshold,
            "default_min_width": cfg.default_min_width,
            "default_min_height": cfg.default_min_height,
            "default_max_aspect_ratio": cfg.default_max_aspect_ratio,
            "max_file_size_mb": cfg.max_file_size_mb,
            "default_dataset_format": DatasetFormat.YOLO.value,
            "reports_dir": str(cfg.resolved_reports_dir),
            "use_hash_cache": True,
            "local_only_privacy_acknowledged": True,
            "telemetry_enabled": False,
            "theme": "light",
        }

    def get_settings(self) -> SettingsPayload:
        merged = self.default_dict()
        with self.db.session_scope() as session:
            rows = session.execute(select(ApplicationSetting)).scalars().all()
            for row in rows:
                if row.key in merged:
                    merged[row.key] = row.value_json

        merged["telemetry_enabled"] = False  # MVP strictly enforces zero telemetry
        merged["app_version"] = __version__
        merged["engine_version"] = __version__
        return SettingsPayload(**merged)

    def update_settings(self, payload: SettingsPayload) -> SettingsPayload:
        data = payload.model_dump()
        data.pop("app_version", None)
        data.pop("engine_version", None)
        data["default_dataset_format"] = (
            payload.default_dataset_format.value
            if isinstance(payload.default_dataset_format, DatasetFormat)
            else str(payload.default_dataset_format)
        )
        # Never allow enabling external telemetry in MVP
        data["telemetry_enabled"] = False

        reports_raw = str(data.get("reports_dir", "")).strip()
        if not reports_raw or contains_traversal_segment(reports_raw):
            raise SecurityValidationError("Invalid reports_dir path.")
        cfg = get_app_config()
        rep_path = Path(reports_raw)
        resolved_reports = rep_path if rep_path.is_absolute() else (cfg.project_root / rep_path).resolve()
        resolved_reports.mkdir(parents=True, exist_ok=True)
        data["reports_dir"] = str(resolved_reports)

        with self.db.session_scope() as session:
            for key, val in data.items():
                existing = session.get(ApplicationSetting, key)
                if existing is None:
                    session.add(ApplicationSetting(key=key, value_json=val))
                else:
                    existing.value_json = val

        return self.get_settings()
