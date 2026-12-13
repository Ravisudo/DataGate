"""Audit report generation, persistence, listing, and safe retrieval."""

from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple
from uuid import uuid4

from sqlalchemy import select

from datagate.core.exceptions import ReportGenerationError, ScanNotFoundError
from datagate.models import Report, Scan
from datagate.reports import render_csv_report, render_html_report, render_json_report
from datagate.schemas import ReportResponse
from datagate.security.paths import sanitize_filename
from datagate.services.scan_service import ScanService
from datagate.services.settings_service import SettingsService
from datagate.storage import DatabaseManager


class ReportService:
    """Generates reproducible HTML, JSON, and CSV reports for completed scans."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.scan_service = ScanService(db)

    def generate_report(
        self,
        scan_id: str,
        fmt: str,
        output_dir: Optional[Path] = None,
    ) -> ReportResponse:
        normalized_fmt = fmt.lower().strip()
        if normalized_fmt not in {"html", "json", "csv"}:
            raise ReportGenerationError(
                f"Unsupported report format '{fmt}'. Choose 'html', 'json', or 'csv'."
            )

        bundle = self.scan_service.build_scan_bundle_for_report(scan_id)

        if normalized_fmt == "html":
            content = render_html_report(bundle)
        elif normalized_fmt == "json":
            content = render_json_report(bundle)
        else:
            content = render_csv_report(bundle)

        settings = SettingsService(self.db).get_settings()
        target_dir = output_dir.resolve() if output_dir else Path(settings.reports_dir).resolve()
        target_dir.mkdir(parents=True, exist_ok=True)

        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        safe_name = sanitize_filename(bundle["scan"]["name"], fallback="datagate_scan")
        filename = f"{safe_name}_{scan_id[:8]}_{stamp}.{normalized_fmt}"
        out_path = (target_dir / filename).resolve()
        if not out_path.is_relative_to(target_dir):
            raise ReportGenerationError("Unsafe output path rejected.")

        out_path.write_text(content, encoding="utf-8")
        size_bytes = out_path.stat().st_size

        with self.db.session_scope() as session:
            rep = Report(
                id=str(uuid4()),
                scan_id=scan_id,
                format=normalized_fmt,
                file_path=str(out_path),
                file_size_bytes=size_bytes,
            )
            session.add(rep)
            session.flush()
            return ReportResponse(
                id=rep.id,
                scan_id=rep.scan_id,
                scan_name=bundle["scan"]["name"],
                format=rep.format,
                file_path=rep.file_path,
                file_size_bytes=rep.file_size_bytes,
                created_at=rep.created_at,
            )

    def list_reports(self, scan_id: Optional[str] = None, limit: int = 100) -> List[ReportResponse]:
        with self.db.session_scope() as session:
            stmt = select(Report, Scan.name).join(Scan, Report.scan_id == Scan.id).order_by(
                Report.created_at.desc()
            )
            if scan_id:
                stmt = stmt.where(Report.scan_id == scan_id)
            rows = session.execute(stmt.limit(limit)).all()
            return [
                ReportResponse(
                    id=rep.id,
                    scan_id=rep.scan_id,
                    scan_name=scan_name,
                    format=rep.format,
                    file_path=rep.file_path,
                    file_size_bytes=rep.file_size_bytes,
                    created_at=rep.created_at,
                )
                for rep, scan_name in rows
            ]

    def get_report_file(self, report_id: str) -> Tuple[ReportResponse, Path, str]:
        with self.db.session_scope() as session:
            row = session.execute(
                select(Report, Scan.name)
                .join(Scan, Report.scan_id == Scan.id)
                .where(Report.id == report_id)
            ).one_or_none()
            if row is None:
                raise ScanNotFoundError(f"Report '{report_id}' not found.")
            rep, scan_name = row
            fpath = Path(rep.file_path)
            if not fpath.is_file():
                raise ReportGenerationError(
                    f"Report file no longer exists on disk at '{fpath}'. Regenerate the report from its scan."
                )
            media = {
                "html": "text/html; charset=utf-8",
                "json": "application/json; charset=utf-8",
                "csv": "text/csv; charset=utf-8",
            }.get(rep.format, "application/octet-stream")
            meta = ReportResponse(
                id=rep.id,
                scan_id=rep.scan_id,
                scan_name=scan_name,
                format=rep.format,
                file_path=rep.file_path,
                file_size_bytes=rep.file_size_bytes,
                created_at=rep.created_at,
            )
            return meta, fpath, media
