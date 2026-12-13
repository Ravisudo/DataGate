"""Documented FastAPI REST endpoints for DataGate."""

from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse, Response

from datagate import ENGINE_NAME, __version__
from datagate.api.deps import ServiceContainer, get_container
from datagate.detectors import ALL_DETECTORS
from datagate.schemas import (
    ClassDistributionResponse,
    ComparisonResponse,
    CreateComparisonRequest,
    CreateReportRequest,
    CreateScanRequest,
    DashboardSummaryResponse,
    DatasetItemResponse,
    DirectoryPickerResponse,
    DuplicateGroupSchema,
    FindingsListResponse,
    HealthResponse,
    InspectPathRequest,
    InspectPathResponse,
    ReportResponse,
    SampleDatasetInfo,
    ScanDetailResponse,
    ScanProgressResponse,
    ScanSummaryResponse,
    ScannedImagesResponse,
    SessionAuthResponse,
    SettingsPayload,
)

router = APIRouter(prefix="/api", tags=["DataGate API"])


@router.get("/health", response_model=HealthResponse, summary="Service health check")
def get_health(container: ServiceContainer = Depends(get_container)) -> HealthResponse:
    return HealthResponse(
        status="ok",
        product="DataGate",
        version=__version__,
        engine=ENGINE_NAME,
        local_mode=True,
        telemetry_enabled=container.config.telemetry_enabled,
        database_ready=True,
    )


@router.get("/auth/session", response_model=SessionAuthResponse, summary="Get local session token")
def get_session_auth(container: ServiceContainer = Depends(get_container)) -> SessionAuthResponse:
    return SessionAuthResponse(
        local_auth_enabled=container.config.local_auth_enabled,
        session_token=container.token_manager.token,
    )


@router.get("/dashboard", response_model=DashboardSummaryResponse, summary="Dashboard summary")
def get_dashboard(
    container: ServiceContainer = Depends(get_container),
) -> DashboardSummaryResponse:
    return container.dashboard_service.get_summary()


@router.get("/detectors", summary="List available quality detectors")
def list_detectors():
    return [
        {
            "name": d.name,
            "version": d.version,
            "category": d.category.value,
            "description": d.description,
        }
        for d in ALL_DETECTORS
    ]


@router.get("/datasets", response_model=List[DatasetItemResponse], summary="List scanned datasets")
def list_datasets(
    container: ServiceContainer = Depends(get_container),
) -> List[DatasetItemResponse]:
    return container.dataset_service.list_datasets()


@router.get(
    "/datasets/samples",
    response_model=List[SampleDatasetInfo],
    summary="List local demonstration sample datasets",
)
def list_samples(
    container: ServiceContainer = Depends(get_container),
) -> List[SampleDatasetInfo]:
    return container.dataset_service.list_sample_datasets()


@router.post(
    "/datasets/inspect-path",
    response_model=InspectPathResponse,
    summary="Validate and inspect a local dataset directory",
)
def inspect_dataset_path(
    body: InspectPathRequest,
    container: ServiceContainer = Depends(get_container),
) -> InspectPathResponse:
    return container.dataset_service.inspect_path(body.path)


@router.post(
    "/system/pick-directory",
    response_model=DirectoryPickerResponse,
    summary="Open native OS folder picker on local desktop",
)
def pick_directory(
    initial_dir: Optional[str] = None,
    container: ServiceContainer = Depends(get_container),
) -> DirectoryPickerResponse:
    return container.dataset_service.pick_local_directory(initial_dir=initial_dir)


@router.post("/scans", response_model=ScanSummaryResponse, status_code=201, summary="Start a dataset scan")
def create_scan(
    body: CreateScanRequest,
    container: ServiceContainer = Depends(get_container),
) -> ScanSummaryResponse:
    return container.scan_service.start_scan(body)


@router.get("/scans", response_model=List[ScanSummaryResponse], summary="List scans")
def list_scans(
    limit: int = Query(default=100, ge=1, le=500),
    status: Optional[str] = None,
    container: ServiceContainer = Depends(get_container),
) -> List[ScanSummaryResponse]:
    return container.scan_service.list_scans(limit=limit, status=status)


@router.get("/scans/{scan_id}", response_model=ScanDetailResponse, summary="Get scan details")
def get_scan(
    scan_id: str,
    container: ServiceContainer = Depends(get_container),
) -> ScanDetailResponse:
    return container.scan_service.get_scan_detail(scan_id)


@router.get("/scans/{scan_id}/progress", response_model=ScanProgressResponse, summary="Get scan live progress")
def get_scan_progress(
    scan_id: str,
    container: ServiceContainer = Depends(get_container),
) -> ScanProgressResponse:
    return container.scan_service.get_progress(scan_id)


@router.post("/scans/{scan_id}/cancel", response_model=ScanProgressResponse, summary="Cancel a running scan")
def cancel_scan(
    scan_id: str,
    container: ServiceContainer = Depends(get_container),
) -> ScanProgressResponse:
    return container.scan_service.cancel_scan(scan_id)


@router.get("/scans/{scan_id}/findings", response_model=FindingsListResponse, summary="Query scan findings")
def get_scan_findings(
    scan_id: str,
    severity: Optional[str] = None,
    detector: Optional[str] = None,
    category: Optional[str] = None,
    split: Optional[str] = None,
    class_name: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(default=200, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    container: ServiceContainer = Depends(get_container),
) -> FindingsListResponse:
    return container.scan_service.get_findings(
        scan_id=scan_id,
        severity=severity,
        detector=detector,
        category=category,
        split=split,
        class_name=class_name,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/scans/{scan_id}/duplicates",
    response_model=List[DuplicateGroupSchema],
    summary="Get duplicate and near-duplicate groups",
)
def get_scan_duplicates(
    scan_id: str,
    group_type: Optional[str] = Query(default=None, pattern="^(exact|near)$"),
    container: ServiceContainer = Depends(get_container),
) -> List[DuplicateGroupSchema]:
    return container.scan_service.get_duplicates(scan_id=scan_id, group_type=group_type)


@router.get(
    "/scans/{scan_id}/distribution",
    response_model=ClassDistributionResponse,
    summary="Get class distribution across splits",
)
def get_scan_distribution(
    scan_id: str,
    container: ServiceContainer = Depends(get_container),
) -> ClassDistributionResponse:
    return container.scan_service.get_distribution(scan_id)


@router.get("/scans/{scan_id}/images", response_model=ScannedImagesResponse, summary="List scanned images and metrics")
def get_scan_images(
    scan_id: str,
    split: Optional[str] = None,
    only_issues: bool = False,
    search: Optional[str] = None,
    sort_by: str = Query(default="path", pattern="^(path|blur_asc|blur_desc|size_desc|annotations_desc)$"),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    container: ServiceContainer = Depends(get_container),
) -> ScannedImagesResponse:
    return container.scan_service.get_images(
        scan_id=scan_id,
        split=split,
        only_issues=only_issues,
        search=search,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
    )


@router.get("/scans/{scan_id}/preview", summary="Render safe thumbnail preview for a scanned image")
def get_scan_image_preview(
    scan_id: str,
    path: Optional[str] = None,
    image_id: Optional[str] = None,
    container: ServiceContainer = Depends(get_container),
):
    content, media_type = container.scan_service.get_image_preview_bytes(
        scan_id=scan_id,
        relative_path=path,
        image_id=image_id,
    )
    return Response(content=content, media_type=media_type)


@router.post("/comparisons", response_model=ComparisonResponse, status_code=201, summary="Compare two scans")
def create_comparison(
    body: CreateComparisonRequest,
    container: ServiceContainer = Depends(get_container),
) -> ComparisonResponse:
    return container.comparison_service.compare_scans(
        base_scan_id=body.base_scan_id,
        target_scan_id=body.target_scan_id,
    )


@router.get("/comparisons", response_model=List[ComparisonResponse], summary="List recent comparisons")
def list_comparisons(
    limit: int = Query(default=50, ge=1, le=200),
    container: ServiceContainer = Depends(get_container),
) -> List[ComparisonResponse]:
    return container.comparison_service.list_comparisons(limit=limit)


@router.post("/reports", response_model=ReportResponse, status_code=201, summary="Generate audit report")
def create_report(
    body: CreateReportRequest,
    container: ServiceContainer = Depends(get_container),
) -> ReportResponse:
    return container.report_service.generate_report(scan_id=body.scan_id, fmt=body.format)


@router.get("/reports", response_model=List[ReportResponse], summary="List generated reports")
def list_reports(
    scan_id: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=500),
    container: ServiceContainer = Depends(get_container),
) -> List[ReportResponse]:
    return container.report_service.list_reports(scan_id=scan_id, limit=limit)


@router.get("/reports/{report_id}", summary="Download or view a generated report")
def get_report(
    report_id: str,
    download: bool = False,
    container: ServiceContainer = Depends(get_container),
):
    meta, fpath, media_type = container.report_service.get_report_file(report_id)
    headers = {}
    if download or meta.format in {"json", "csv"}:
        headers["Content-Disposition"] = f'attachment; filename="{Path(fpath).name}"'
    return FileResponse(path=str(fpath), media_type=media_type, headers=headers)


@router.get("/settings", response_model=SettingsPayload, summary="Get persisted application settings")
def get_settings(container: ServiceContainer = Depends(get_container)) -> SettingsPayload:
    return container.settings_service.get_settings()


@router.put("/settings", response_model=SettingsPayload, summary="Update persisted application settings")
def update_settings(
    body: SettingsPayload,
    container: ServiceContainer = Depends(get_container),
) -> SettingsPayload:
    return container.settings_service.update_settings(body)
