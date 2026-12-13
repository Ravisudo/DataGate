"""Real-data dashboard aggregation service (zero fabricated operational metrics)."""

from sqlalchemy import func, select

from datagate.core.enums import ScanStatus
from datagate.models import Dataset, Scan
from datagate.schemas import DashboardSummaryResponse
from datagate.services.report_service import ReportService
from datagate.services.scan_service import ScanService
from datagate.storage import DatabaseManager


class DashboardService:
    """Computes genuine aggregate metrics from SQLite scan history."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.scan_service = ScanService(db)
        self.report_service = ReportService(db)

    def get_summary(self) -> DashboardSummaryResponse:
        with self.db.session_scope() as session:
            total_datasets = int(session.execute(select(func.count(Dataset.id))).scalar_one() or 0)
            total_scans = int(session.execute(select(func.count(Scan.id))).scalar_one() or 0)
            completed_scans = int(
                session.execute(
                    select(func.count(Scan.id)).where(Scan.status == ScanStatus.COMPLETED.value)
                ).scalar_one()
                or 0
            )
            active_scans = int(
                session.execute(
                    select(func.count(Scan.id)).where(
                        Scan.status.in_([ScanStatus.PENDING.value, ScanStatus.RUNNING.value])
                    )
                ).scalar_one()
                or 0
            )

            # Sum issues across each dataset's latest completed scan so rescans don't double-count
            datasets = session.execute(select(Dataset)).scalars().all()
            latest_issues_total = 0
            latest_critical_total = 0
            for ds in datasets:
                latest_completed = session.execute(
                    select(Scan)
                    .where(Scan.dataset_id == ds.id, Scan.status == ScanStatus.COMPLETED.value)
                    .order_by(Scan.started_at.desc())
                    .limit(1)
                ).scalar_one_or_none()
                if latest_completed is not None:
                    latest_issues_total += latest_completed.total_issues
                    latest_critical_total += latest_completed.critical_count

            trend_scans = session.execute(
                select(Scan)
                .where(Scan.status == ScanStatus.COMPLETED.value)
                .order_by(Scan.started_at.asc())
                .limit(20)
            ).scalars().all()
            quality_trend = [
                {
                    "scan_id": s.id,
                    "name": s.name,
                    "started_at": s.started_at.isoformat(),
                    "quality_score": s.quality_score,
                    "total_issues": s.total_issues,
                    "critical_count": s.critical_count,
                }
                for s in trend_scans
            ]

        recent_scans = self.scan_service.list_scans(limit=10)
        recent_reports = self.report_service.list_reports(limit=8)

        return DashboardSummaryResponse(
            total_datasets=total_datasets,
            total_scans=total_scans,
            completed_scans=completed_scans,
            active_scans=active_scans,
            total_issues_across_latest=latest_issues_total,
            critical_issues_across_latest=latest_critical_total,
            recent_scans=recent_scans,
            recent_reports=recent_reports,
            quality_trend=quality_trend,
        )
