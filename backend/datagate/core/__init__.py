"""Core package exports."""

from datagate.core.enums import (
    Certainty,
    DatasetFormat,
    IssueCategory,
    SEVERITY_EXPLANATIONS,
    SEVERITY_ORDER,
    ScanStatus,
    Severity,
)
from datagate.core.exceptions import (
    DataGateError,
    InvalidDatasetPathError,
    ReportGenerationError,
    ScanCancelledError,
    ScanNotFoundError,
    SecurityValidationError,
    UnsupportedFormatError,
)
from datagate.core.progress import CancellationToken, ProgressSnapshot, ProgressTracker

__all__ = [
    "Certainty",
    "DatasetFormat",
    "IssueCategory",
    "SEVERITY_EXPLANATIONS",
    "SEVERITY_ORDER",
    "ScanStatus",
    "Severity",
    "DataGateError",
    "InvalidDatasetPathError",
    "ReportGenerationError",
    "ScanCancelledError",
    "ScanNotFoundError",
    "SecurityValidationError",
    "UnsupportedFormatError",
    "CancellationToken",
    "ProgressSnapshot",
    "ProgressTracker",
]
