"""Parser registry and local dataset format auto-detection hints."""

from pathlib import Path
from typing import Any, Dict, List

from datagate.core.enums import DatasetFormat
from datagate.core.exceptions import UnsupportedFormatError
from datagate.parsers.base import DatasetFormatParser
from datagate.parsers.coco import CocoDatasetParser
from datagate.parsers.unlabelled import UnlabelledDatasetParser
from datagate.parsers.yolo import YoloDatasetParser
from datagate.security.paths import check_symlink_within_root

SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

_PARSERS: Dict[DatasetFormat, DatasetFormatParser] = {
    DatasetFormat.YOLO: YoloDatasetParser(),
    DatasetFormat.COCO: CocoDatasetParser(),
    DatasetFormat.UNLABELLED: UnlabelledDatasetParser(),
}


def get_parser(dataset_format: DatasetFormat) -> DatasetFormatParser:
    parser = _PARSERS.get(dataset_format)
    if parser is None:
        raise UnsupportedFormatError(f"Dataset format '{dataset_format}' is not supported.")
    return parser


def inspect_directory_layout(root: Path, max_sample_walk: int = 5000) -> Dict[str, Any]:
    """Quickly inspect a local dataset folder to provide format, split, and class hints."""
    image_count = 0
    txt_label_count = 0
    json_files: List[str] = []
    yaml_files: List[str] = []
    detected_splits: set[str] = set()
    truncated = False

    split_aliases = {
        "train": "train",
        "training": "train",
        "val": "val",
        "valid": "val",
        "validation": "val",
        "test": "test",
        "testing": "test",
    }

    visited = 0
    for item in root.rglob("*"):
        if visited >= max_sample_walk:
            truncated = True
            break
        visited += 1
        if check_symlink_within_root(item, root) is not None or not item.is_file():
            continue
        rel = item.relative_to(root)
        parts_lower = [p.lower() for p in rel.parts[:-1]]
        for p in parts_lower:
            if p in split_aliases:
                detected_splits.add(split_aliases[p])

        ext = item.suffix.lower()
        if ext in SUPPORTED_IMAGE_EXTENSIONS:
            image_count += 1
        elif ext == ".txt" and item.name.lower() not in {"classes.txt", "readme.txt", "license.txt"}:
            txt_label_count += 1
        elif ext == ".json" and item.name.lower() not in {"package.json", "tsconfig.json"}:
            json_files.append(rel.as_posix())
        elif ext in {".yaml", ".yml"}:
            yaml_files.append(rel.as_posix())

    suggested_format = DatasetFormat.UNLABELLED.value
    if json_files and txt_label_count == 0:
        suggested_format = DatasetFormat.COCO.value
    elif txt_label_count > 0 or yaml_files:
        suggested_format = DatasetFormat.YOLO.value

    return {
        "root_path": str(root),
        "suggested_format": suggested_format,
        "sample_image_count": image_count,
        "sample_txt_count": txt_label_count,
        "json_files": json_files[:20],
        "yaml_files": yaml_files[:10],
        "detected_splits": sorted(detected_splits),
        "inspection_truncated": truncated,
    }
