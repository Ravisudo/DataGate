"""Standardized dataclasses shared across scanners, parsers, and detectors."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from datagate.core.enums import Certainty, DatasetFormat, IssueCategory, Severity


@dataclass
class ScanConfigData:
    """Reproducible configuration parameters for a single dataset scan."""

    dataset_path: str
    scan_name: str
    dataset_format: DatasetFormat = DatasetFormat.YOLO
    enabled_detectors: List[str] = field(
        default_factory=lambda: [
            "file_integrity",
            "exact_duplicates",
            "near_duplicates",
            "image_quality",
            "annotation_validation",
            "annotation_anomaly",
            "class_distribution",
            "dataset_leakage",
        ]
    )
    split_folders: Dict[str, str] = field(
        default_factory=lambda: {"train": "train", "val": "val", "test": "test"}
    )
    class_names: Dict[int, str] = field(default_factory=dict)
    workers: int = 4
    phash_max_distance: int = 8
    blur_laplacian_threshold: float = 100.0
    min_width: int = 64
    min_height: int = 64
    max_aspect_ratio: float = 6.0
    max_file_size_mb: int = 50
    min_bbox_area_ratio: float = 0.0001
    max_bbox_area_ratio: float = 0.95
    imbalance_ratio_threshold: float = 10.0
    use_hash_cache: bool = True
    coco_annotation_files: List[str] = field(default_factory=list)


@dataclass
class DiscoveredFile:
    absolute_path: Path
    relative_path: str
    extension: str
    file_size_bytes: int
    mtime_ns: int
    split: str = "unspecified"
    is_supported_image: bool = False
    is_symlink: bool = False
    symlink_error: Optional[str] = None


@dataclass
class SkippedFileRecord:
    relative_path: str
    reason: str
    file_size_bytes: int = 0


@dataclass
class ImageInspectionResult:
    relative_path: str
    canonical_path: str
    split: str
    file_size_bytes: int
    mtime_ns: int
    extension: str
    is_valid: bool = False
    is_corrupted: bool = False
    corruption_reason: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    aspect_ratio: Optional[float] = None
    format_name: Optional[str] = None
    color_mode: Optional[str] = None
    is_grayscale: bool = False
    mean_r: Optional[float] = None
    mean_g: Optional[float] = None
    mean_b: Optional[float] = None
    std_brightness: Optional[float] = None
    blur_score: Optional[float] = None
    sha256: Optional[str] = None
    phash: Optional[str] = None


@dataclass
class ParsedAnnotation:
    image_relative_path: Optional[str]
    annotation_file: str
    split: str
    class_id: Optional[int]
    class_name: Optional[str]
    # Normalized [0, 1] x_center, y_center, width, height when convertible, else raw pixel values
    bbox: List[float] = field(default_factory=list)
    bbox_is_normalized: bool = True
    line_or_record_index: Optional[int] = None
    raw_record: Dict[str, Any] = field(default_factory=dict)
    parse_errors: List[str] = field(default_factory=list)


@dataclass
class ParsedDataset:
    dataset_format: DatasetFormat
    class_names: Dict[int, str] = field(default_factory=dict)
    annotations_by_image: Dict[str, List[ParsedAnnotation]] = field(default_factory=dict)
    images_without_labels: List[str] = field(default_factory=list)
    orphan_label_files: List[str] = field(default_factory=list)
    empty_label_files: List[str] = field(default_factory=list)
    missing_referenced_images: List[Dict[str, Any]] = field(default_factory=list)
    malformed_records: List[Dict[str, Any]] = field(default_factory=list)
    duplicate_or_conflicting_refs: List[Dict[str, Any]] = field(default_factory=list)
    total_annotations: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DetectorFinding:
    """Standard finding payload returned by every DataGate detector."""

    issue_id: str
    detector_name: str
    detector_version: str
    category: IssueCategory
    severity: Severity
    certainty: Certainty
    title: str
    description: str
    file_path: Optional[str] = None
    split: Optional[str] = None
    class_name: Optional[str] = None
    evidence: Dict[str, Any] = field(default_factory=dict)
    why_flagged: str = ""
    possible_consequences: str = ""
    recommended_next_step: str = ""
    sample_paths: List[str] = field(default_factory=list)


@dataclass
class DuplicateGroupMemberData:
    relative_path: str
    split: str
    sha256: Optional[str]
    phash: Optional[str]
    hamming_distance_to_anchor: int
    similarity_to_anchor: float
    file_size_bytes: int
    width: Optional[int]
    height: Optional[int]


@dataclass
class DuplicateGroupData:
    group_type: str  # "exact" | "near"
    signature: str
    max_hamming_distance: int
    min_similarity: float
    splits_involved: List[str]
    is_cross_split: bool
    members: List[DuplicateGroupMemberData] = field(default_factory=list)

    @property
    def member_count(self) -> int:
        return len(self.members)


@dataclass
class ClassDistributionRow:
    split: str
    class_id: int
    class_name: str
    image_count: int
    annotation_count: int


@dataclass
class DetectorRunRecord:
    detector_name: str
    detector_version: str
    status: str
    issues_count: int
    duration_ms: float
    summary: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ScanExecutionResult:
    scan_id: str
    dataset_root: Path
    config: ScanConfigData
    images: List[ImageInspectionResult]
    skipped_files: List[SkippedFileRecord]
    parsed_dataset: ParsedDataset
    findings: List[DetectorFinding]
    duplicate_groups: List[DuplicateGroupData]
    class_distribution: List[ClassDistributionRow]
    detector_runs: List[DetectorRunRecord]
    duration_seconds: float
    was_cancelled: bool = False
