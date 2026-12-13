"""Abstract base class for dataset format parsers."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import List

from datagate.core.enums import DatasetFormat
from datagate.core.progress import CancellationToken
from datagate.core.types import DiscoveredFile, ParsedDataset, ScanConfigData


class DatasetFormatParser(ABC):
    """Interface implemented by every dataset format parser (YOLO, COCO, Unlabelled, future formats)."""

    format: DatasetFormat

    @abstractmethod
    def parse(
        self,
        root: Path,
        discovered_images: List[DiscoveredFile],
        config: ScanConfigData,
        cancellation_token: CancellationToken,
    ) -> ParsedDataset:
        """Parse dataset metadata and annotations without modifying files on disk."""
        raise NotImplementedError
