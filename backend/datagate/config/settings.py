"""Application configuration loaded from environment variables and defaults."""

from functools import lru_cache
from pathlib import Path
from typing import List

from PIL import Image
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_project_root() -> Path:
    # Resolves from backend/datagate/config/settings.py -> d:\DataGate
    return Path(__file__).resolve().parents[3]


class AppConfig(BaseSettings):
    """Runtime settings for DataGate local API and scanning engine."""

    model_config = SettingsConfigDict(
        env_prefix="DATAGATE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = "127.0.0.1"
    port: int = 8420
    allowed_origins_raw: str = Field(
        default="http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8420,http://localhost:8420",
        alias="DATAGATE_ALLOWED_ORIGINS",
    )

    db_path: str = "./datagate_data/datagate.db"
    reports_dir: str = "./reports"

    local_auth_enabled: bool = True
    telemetry_enabled: bool = False

    default_workers: int = 4
    max_image_pixels: int = 89_478_485
    max_file_size_mb: int = 50
    default_phash_threshold: int = 8
    default_blur_threshold: float = 100.0
    default_min_width: int = 64
    default_min_height: int = 64
    default_max_aspect_ratio: float = 6.0

    @property
    def project_root(self) -> Path:
        return _default_project_root()

    @property
    def resolved_db_path(self) -> Path:
        p = Path(self.db_path)
        return p if p.is_absolute() else (self.project_root / p).resolve()

    @property
    def resolved_reports_dir(self) -> Path:
        p = Path(self.reports_dir)
        return p if p.is_absolute() else (self.project_root / p).resolve()

    @property
    def allowed_origins(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins_raw.split(",") if o.strip()]

    def apply_image_safety_limits(self) -> None:
        """Configure Pillow decompression-bomb limits globally."""
        Image.MAX_IMAGE_PIXELS = self.max_image_pixels


@lru_cache(maxsize=1)
def get_app_config() -> AppConfig:
    cfg = AppConfig()
    cfg.apply_image_safety_limits()
    return cfg
