"""Domain enums used across scanners, detectors, API schemas, and persistence."""

from enum import Enum


class DatasetFormat(str, Enum):
    YOLO = "yolo"
    COCO = "coco"
    UNLABELLED = "unlabelled"


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


SEVERITY_ORDER = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
    Severity.INFO: 4,
}


SEVERITY_EXPLANATIONS = {
    Severity.CRITICAL: (
        "Severe data integrity or annotation failure that can cause training crashes, "
        "silent sample drops, or invalid evaluation results."
    ),
    Severity.HIGH: (
        "High-impact issue such as exact/cross-split duplication or major annotation defects "
        "likely to distort model training or benchmark metrics."
    ),
    Severity.MEDIUM: (
        "Moderate quality or consistency issue (e.g., near-duplicates, blur heuristics, "
        "class imbalance, or suboptimal bounds) warranting review."
    ),
    Severity.LOW: (
        "Minor quality, resolution, or metadata irregularity that may affect edge cases."
    ),
    Severity.INFO: (
        "Informational observation or statistical summary provided for transparency."
    ),
}


class Certainty(str, Enum):
    DETERMINISTIC = "DETERMINISTIC"
    HEURISTIC = "HEURISTIC"
    REVIEW_RECOMMENDED = "REVIEW_RECOMMENDED"


class ScanStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


class IssueCategory(str, Enum):
    FILE_INTEGRITY = "file_integrity"
    DUPLICATES = "duplicates"
    IMAGE_QUALITY = "image_quality"
    ANNOTATIONS = "annotations"
    CLASS_DISTRIBUTION = "class_distribution"
    DATASET_LEAKAGE = "dataset_leakage"
