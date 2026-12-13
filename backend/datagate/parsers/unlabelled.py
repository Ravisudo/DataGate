"""Parser for unlabelled image datasets (no annotation files required)."""

from pathlib import Path
from typing import List

from datagate.core.enums import DatasetFormat
from datagate.core.progress import CancellationToken
from datagate.core.types import DiscoveredFile, ParsedDataset, ScanConfigData
from datagate.parsers.base import DatasetFormatParser


class UnlabelledDatasetParser(DatasetFormatParser):
    """Handles unlabelled image collections cleanly while preserving split detection."""

    format = DatasetFormat.UNLABELLED

    def parse(
        self,
        root: Path,
        discovered_images: List[DiscoveredFile],
        config: ScanConfigData,
        cancellation_token: CancellationToken,
    ) -> ParsedDataset:
        cancellation_token.raise_if_cancelled()
        parsed = ParsedDataset(dataset_format=DatasetFormat.UNLABELLED)
        for img in discovered_images:
            if img.is_supported_image:
                parsed.annotations_by_image[img.relative_path] = []
        parsed.metadata = {"image_count": len(parsed.annotations_by_image)}
        return parsed
