"""Pydantic v2 request and response schemas for the DataGate REST API."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from datagate.core.enums import Certainty, DatasetFormat, IssueCategory, ScanStatus, Severity


class HealthResponse(BaseModel):
    status: str
    product: str
    version: str
    engine: str
    local_mode: bool
    telemetry_enabled: bool
    database_ready: bool


class SessionAuthResponse(BaseModel):
    local_auth_enabled: bool
    session_token: str


class InspectPathRequest(BaseModel):
    path: str = Field(..., min_length=1, max_length=1024)


class InspectPathResponse(BaseModel):
    valid: bool
    root_path: str
    suggested_format: str
    sample_image_count: int
    sample_txt_count: int
    json_files: List[str]
    yaml_files: List[str]
    detected_splits: List[str]
    inspection_truncated: bool


class DirectoryPickerResponse(BaseModel):
    selected: bool
    path: Optional[str] = None
    cancelled: bool = False
    message: Optional[str] = None


class SampleDatasetInfo(BaseModel):
    name: str
    path: str
    format: str
    description: str


class CreateScanRequest(BaseModel):
    dataset_path: str = Field(..., min_length=1, max_length=1024)
    scan_name: Optional[str] = Field(default=None, max_length=200)
    dataset_format: DatasetFormat = DatasetFormat.YOLO
    enabled_detectors: Optional[List[str]] = None
    split_folders: Dict[str, str] = Field(
        default_factory=lambda: {"train": "train", "val": "val", "test": "test"}
    )
    class_names: Dict[int, str] = Field(default_factory=dict)
    coco_annotation_files: List[str] = Field(default_factory=list)
    workers: Optional[int] = Field(default=None, ge=1, le=16)
    phash_max_distance: Optional[int] = Field(default=None, ge=0, le=32)
    blur_laplacian_threshold: Optional[float] = Field(default=None, ge=0.0, le=10000.0)
    min_width: Optional[int] = Field(default=None, ge=1, le=10000)
    min_height: Optional[int] = Field(default=None, ge=1, le=10000)
    max_aspect_ratio: Optional[float] = Field(default=None, ge=1.1, le=100.0)
    max_file_size_mb: Optional[int] = Field(default=None, ge=1, le=2048)
    min_bbox_area_ratio: Optional[float] = Field(default=0.0001, ge=0.0, le=0.5)
    max_bbox_area_ratio: Optional[float] = Field(default=0.95, ge=0.1, le=1.0)
    imbalance_ratio_threshold: Optional[float] = Field(default=10.0, ge=1.5, le=1000.0)
    use_hash_cache: bool = True


class ScanProgressResponse(BaseModel):
    scan_id: str
    status: str
    current_stage: str
    current_detector: str
    files_processed: int
    total_files: int
    progress_pct: float
    elapsed_seconds: float
    issues_found: int
    skipped_count: int
    severity_counts: Dict[str, int]
    updated_at: Optional[datetime] = None


class DetectorRunSchema(BaseModel):
    detector_name: str
    detector_version: str
    status: str
    issues_count: int
    duration_ms: float
    summary: Dict[str, Any] = Field(default_factory=dict)


class ScanSummaryResponse(BaseModel):
    id: str
    dataset_id: str
    name: str
    status: str
    format: str
    root_path: str
    dataset_exists_on_disk: bool = True
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_seconds: float
    total_files: int
    files_processed: int
    skipped_files_count: int
    total_images: int
    valid_images: int
    corrupted_images: int
    total_annotations: int
    total_issues: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    info_count: int
    quality_score: Optional[float] = None
    engine_version: str


class ScanDetailResponse(ScanSummaryResponse):
    config: Dict[str, Any]
    summary: Dict[str, Any]
    error_message: Optional[str] = None
    detector_runs: List[DetectorRunSchema] = Field(default_factory=list)
    skipped_files: List[Dict[str, Any]] = Field(default_factory=list)


class FindingResponse(BaseModel):
    id: int
    issue_id: str
    detector_name: str
    detector_version: str
    category: str
    severity: str
    certainty: str
    title: str
    description: str
    file_path: Optional[str] = None
    split: Optional[str] = None
    class_name: Optional[str] = None
    evidence: Dict[str, Any] = Field(default_factory=dict)
    why_flagged: str
    possible_consequences: str
    recommended_next_step: str
    sample_paths: List[str] = Field(default_factory=list)


class FindingsListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[FindingResponse]


class DuplicateGroupMemberSchema(BaseModel):
    scanned_image_id: Optional[str] = None
    relative_path: str
    split: str
    sha256: Optional[str] = None
    phash: Optional[str] = None
    hamming_distance_to_anchor: int
    similarity_to_anchor: float
    file_size_bytes: int
    width: Optional[int] = None
    height: Optional[int] = None


class DuplicateGroupSchema(BaseModel):
    id: str
    group_type: str
    signature: str
    max_hamming_distance: int
    min_similarity: float
    splits_involved: List[str]
    is_cross_split: bool
    member_count: int
    members: List[DuplicateGroupMemberSchema]


class ClassDistributionItem(BaseModel):
    split: str
    class_id: int
    class_name: str
    image_count: int
    annotation_count: int


class ClassDistributionResponse(BaseModel):
    items: List[ClassDistributionItem]
    totals_by_class: List[Dict[str, Any]]
    totals_by_split: List[Dict[str, Any]]
    disclaimer: str = (
        "Class counts reflect observed annotation frequencies only. Unequal counts do not "
        "by themselves establish demographic, cultural, or model bias."
    )


class ScannedImageBoxSchema(BaseModel):
    class_id: Optional[int] = None
    class_name: str = "unknown"
    x1: float
    y1: float
    x2: float
    y2: float
    area_ratio: Optional[float] = None
    valid: bool = True
    error: Optional[str] = None


class ScannedImageSchema(BaseModel):
    id: str
    relative_path: str
    split: str
    file_size_bytes: int
    width: Optional[int] = None
    height: Optional[int] = None
    aspect_ratio: Optional[float] = None
    format_name: Optional[str] = None
    color_mode: Optional[str] = None
    is_grayscale: bool
    mean_r: Optional[float] = None
    mean_g: Optional[float] = None
    mean_b: Optional[float] = None
    std_brightness: Optional[float] = None
    blur_score: Optional[float] = None
    sha256: Optional[str] = None
    phash: Optional[str] = None
    is_corrupted: bool
    is_valid: bool
    annotation_count: int
    labels: List[str] = Field(default_factory=list)
    boxes: List[ScannedImageBoxSchema] = Field(default_factory=list)


class ScannedImagesResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[ScannedImageSchema]
    quality_summary: Dict[str, Any] = Field(default_factory=dict)


class CreateComparisonRequest(BaseModel):
    base_scan_id: str
    target_scan_id: str


class ComparisonResponse(BaseModel):
    id: str
    base_scan_id: str
    target_scan_id: str
    created_at: datetime
    summary: Dict[str, Any]


class CreateReportRequest(BaseModel):
    scan_id: str
    format: str = Field(..., pattern="^(html|json|csv)$")


class ReportResponse(BaseModel):
    id: str
    scan_id: str
    scan_name: Optional[str] = None
    format: str
    file_path: str
    file_size_bytes: int
    created_at: datetime


class DatasetItemResponse(BaseModel):
    id: str
    name: str
    root_path: str
    format: str
    exists_on_disk: bool
    created_at: datetime
    last_scan_at: Optional[datetime] = None
    total_scans: int
    latest_scan_id: Optional[str] = None
    latest_status: Optional[str] = None
    latest_quality_score: Optional[float] = None
    latest_total_images: Optional[int] = None
    latest_total_issues: Optional[int] = None


class SettingsPayload(BaseModel):
    default_workers: int = Field(default=4, ge=1, le=16)
    default_phash_threshold: int = Field(default=8, ge=0, le=32)
    default_blur_threshold: float = Field(default=100.0, ge=0.0, le=10000.0)
    default_min_width: int = Field(default=64, ge=1, le=10000)
    default_min_height: int = Field(default=64, ge=1, le=10000)
    default_max_aspect_ratio: float = Field(default=6.0, ge=1.1, le=100.0)
    max_file_size_mb: int = Field(default=50, ge=1, le=2048)
    default_dataset_format: DatasetFormat = DatasetFormat.YOLO
    reports_dir: str = "./reports"
    use_hash_cache: bool = True
    local_only_privacy_acknowledged: bool = True
    telemetry_enabled: bool = False
    theme: str = Field(default="light", pattern="^(light|dark)$")
    app_version: str = "0.1.0"
    engine_version: str = "0.1.0"


class DashboardSummaryResponse(BaseModel):
    total_datasets: int
    total_scans: int
    completed_scans: int
    active_scans: int
    total_issues_across_latest: int
    critical_issues_across_latest: int
    recent_scans: List[ScanSummaryResponse]
    recent_reports: List[ReportResponse]
    quality_trend: List[Dict[str, Any]]
