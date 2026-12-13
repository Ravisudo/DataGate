"""Base detector abstractions and shared execution context."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List

from datagate.core.enums import IssueCategory
from datagate.core.progress import CancellationToken, ProgressTracker
from datagate.core.types import (
    ClassDistributionRow,
    DetectorFinding,
    DiscoveredFile,
    DuplicateGroupData,
    ImageInspectionResult,
    ParsedDataset,
    ScanConfigData,
    SkippedFileRecord,
)


@dataclass
class DetectorContext:
    """Read-only shared scan artifacts passed to every detector."""

    scan_id: str
    config: ScanConfigData
    discovered_files: List[DiscoveredFile]
    images: List[ImageInspectionResult]
    skipped_files: List[SkippedFileRecord]
    parsed_dataset: ParsedDataset
    cancellation_token: CancellationToken
    progress_tracker: ProgressTracker


@dataclass
class DetectorResult:
    """Standard output returned by every detector run."""

    findings: List[DetectorFinding] = field(default_factory=list)
    duplicate_groups: List[DuplicateGroupData] = field(default_factory=list)
    class_distribution: List[ClassDistributionRow] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)


class BaseDetector(ABC):
    """Interface for independent, composable DataGate quality detectors."""

    name: str
    version: str = "1.0.0"
    category: IssueCategory
    description: str = ""

    @abstractmethod
    def run(self, context: DetectorContext) -> DetectorResult:
        raise NotImplementedError
