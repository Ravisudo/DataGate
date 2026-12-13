"""YOLO object-detection directory and label parser."""

import math
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import yaml

from datagate.core.enums import DatasetFormat
from datagate.core.progress import CancellationToken
from datagate.core.types import DiscoveredFile, ParsedAnnotation, ParsedDataset, ScanConfigData
from datagate.parsers.base import DatasetFormatParser
from datagate.security.paths import check_symlink_within_root

_RESERVED_NON_LABEL_TXT = {
    "classes.txt",
    "obj.names",
    "readme.txt",
    "license.txt",
    "notes.txt",
    "train.txt",
    "val.txt",
    "valid.txt",
    "test.txt",
}


def _load_yolo_class_names(root: Path, config: ScanConfigData) -> Dict[int, str]:
    """Load class names from config overrides, data.yaml/dataset.yaml, or classes.txt."""
    if config.class_names:
        return dict(config.class_names)

    for yaml_name in ("data.yaml", "dataset.yaml", "yolo.yaml"):
        candidate = root / yaml_name
        if candidate.is_file() and check_symlink_within_root(candidate, root) is None:
            try:
                raw = yaml.safe_load(candidate.read_text(encoding="utf-8", errors="replace"))
            except yaml.YAMLError:
                raw = None
            if isinstance(raw, dict) and "names" in raw:
                names_val = raw["names"]
                if isinstance(names_val, list):
                    return {idx: str(name) for idx, name in enumerate(names_val)}
                if isinstance(names_val, dict):
                    parsed: Dict[int, str] = {}
                    for k, v in names_val.items():
                        try:
                            parsed[int(k)] = str(v)
                        except (TypeError, ValueError):
                            continue
                    if parsed:
                        return parsed

    for txt_name in ("classes.txt", "obj.names"):
        for candidate in [root / txt_name, root / "labels" / txt_name]:
            if candidate.is_file() and check_symlink_within_root(candidate, root) is None:
                lines = [
                    line.strip()
                    for line in candidate.read_text(encoding="utf-8", errors="replace").splitlines()
                    if line.strip()
                ]
                if lines:
                    return {idx: line for idx, line in enumerate(lines)}

    return {}


def _expected_label_rel_paths(image_rel_path: str) -> List[str]:
    """Compute candidate YOLO .txt relative paths for a given image relative path."""
    norm = image_rel_path.replace("\\", "/")
    p = Path(norm)
    stem_txt = p.with_suffix(".txt").as_posix()
    parts = p.parts

    candidates: List[str] = []
    # Swap any 'images' path segment with 'labels' (supports images/train/a.jpg & train/images/a.jpg)
    if "images" in parts:
        swapped = list(parts)
        for idx, part in enumerate(swapped):
            if part.lower() == "images":
                swapped[idx] = "labels"
                break
        candidates.append(Path(*swapped).with_suffix(".txt").as_posix())

    # Flat sibling label: same folder with .txt extension
    if stem_txt not in candidates:
        candidates.append(stem_txt)

    # Fallback: labels/<split>/<stem>.txt or labels/<stem>.txt
    if len(parts) >= 2:
        candidates.append(f"labels/{parts[0]}/{p.stem}.txt")
    candidates.append(f"labels/{p.stem}.txt")
    return list(dict.fromkeys(candidates))


def _is_likely_yolo_label_txt(rel_path: str) -> bool:
    """Return True if a .txt file appears to be a YOLO label file rather than dataset notes."""
    p = Path(rel_path)
    if p.name.lower() in _RESERVED_NON_LABEL_TXT:
        return False
    lower_parts = [part.lower() for part in p.parts]
    if "labels" in lower_parts:
        return True
    # Only treat root/split-level .txt files outside labels/ as label files if not in hidden dirs
    return not any(part.startswith(".") for part in p.parts)


class YoloDatasetParser(DatasetFormatParser):
    """Parses YOLO object detection datasets across standard split/folder layouts."""

    format = DatasetFormat.YOLO

    def parse(
        self,
        root: Path,
        discovered_images: List[DiscoveredFile],
        config: ScanConfigData,
        cancellation_token: CancellationToken,
    ) -> ParsedDataset:
        class_names = _load_yolo_class_names(root, config)
        parsed = ParsedDataset(dataset_format=DatasetFormat.YOLO, class_names=class_names)

        # Index all readable .txt files under root safely
        txt_files_by_rel: Dict[str, Path] = {}
        for item in root.rglob("*.txt"):
            cancellation_token.raise_if_cancelled()
            if check_symlink_within_root(item, root) is not None:
                continue
            if not item.is_file():
                continue
            rel = item.relative_to(root).as_posix()
            if _is_likely_yolo_label_txt(rel):
                txt_files_by_rel[rel] = item

        matched_txt_rels: Set[str] = set()
        image_by_rel: Dict[str, DiscoveredFile] = {
            img.relative_path: img for img in discovered_images if img.is_supported_image
        }

        for img_rel, img_info in image_by_rel.items():
            cancellation_token.raise_if_cancelled()
            candidates = _expected_label_rel_paths(img_rel)
            matched_rel: Optional[str] = None
            for cand in candidates:
                if cand in txt_files_by_rel:
                    matched_rel = cand
                    break

            if matched_rel is None:
                parsed.images_without_labels.append(img_rel)
                parsed.annotations_by_image[img_rel] = []
                continue

            matched_txt_rels.add(matched_rel)
            label_path = txt_files_by_rel[matched_rel]
            annotations, is_empty = self._parse_label_file(
                label_path=label_path,
                label_rel=matched_rel,
                img_rel=img_rel,
                split=img_info.split,
                class_names=class_names,
            )
            if is_empty:
                parsed.empty_label_files.append(matched_rel)
            parsed.annotations_by_image[img_rel] = annotations
            parsed.total_annotations += len(annotations)

        # Identify orphan .txt label files that have no matching image
        for txt_rel, txt_path in sorted(txt_files_by_rel.items()):
            if txt_rel in matched_txt_rels:
                continue
            # Ignore non-labels-folder txt files unless they actually sit in a labels folder
            # OR look like YOLO coordinate rows (or empty inside image folders)
            lower_parts = [p.lower() for p in Path(txt_rel).parts]
            if "labels" in lower_parts or self._looks_like_yolo_content(txt_path):
                parsed.orphan_label_files.append(txt_rel)

        parsed.metadata = {
            "label_files_matched": len(matched_txt_rels),
            "orphan_label_files_count": len(parsed.orphan_label_files),
            "empty_label_files_count": len(parsed.empty_label_files),
            "images_without_labels_count": len(parsed.images_without_labels),
            "class_mapping_loaded": len(class_names) > 0,
        }
        return parsed

    @staticmethod
    def _looks_like_yolo_content(txt_path: Path) -> bool:
        try:
            text = txt_path.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return False
        if not text:
            return False
        first_tokens = text.splitlines()[0].split()
        if len(first_tokens) != 5:
            return False
        try:
            int(first_tokens[0])
            all(math.isfinite(float(v)) for v in first_tokens[1:])
            return True
        except ValueError:
            return False

    @staticmethod
    def _parse_label_file(
        label_path: Path,
        label_rel: str,
        img_rel: str,
        split: str,
        class_names: Dict[int, str],
    ) -> Tuple[List[ParsedAnnotation], bool]:
        try:
            raw_bytes = label_path.read_bytes()
        except OSError as exc:
            return [
                ParsedAnnotation(
                    image_relative_path=img_rel,
                    annotation_file=label_rel,
                    split=split,
                    class_id=None,
                    class_name=None,
                    parse_errors=[f"Failed to read label file: {exc}"],
                )
            ], False

        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            return [
                ParsedAnnotation(
                    image_relative_path=img_rel,
                    annotation_file=label_rel,
                    split=split,
                    class_id=None,
                    class_name=None,
                    parse_errors=[f"Label file is not valid UTF-8: {exc}"],
                )
            ], False

        lines = text.splitlines()
        non_blank = [(idx + 1, line.strip()) for idx, line in enumerate(lines) if line.strip()]
        if not non_blank:
            return [], True

        annotations: List[ParsedAnnotation] = []
        for line_no, line in non_blank:
            tokens = line.split()
            errors: List[str] = []
            class_id: Optional[int] = None
            class_name: Optional[str] = None
            bbox: List[float] = []

            if len(tokens) != 5:
                errors.append(
                    f"Expected 5 columns (<class_id> <x_center> <y_center> <width> <height>), got {len(tokens)}."
                )
            else:
                try:
                    class_id = int(tokens[0])
                    class_name = class_names.get(class_id)
                except ValueError:
                    errors.append(f"Invalid non-integer class_id '{tokens[0]}'.")

                coords: List[float] = []
                for coord_name, raw_val in zip(("x_center", "y_center", "width", "height"), tokens[1:]):
                    try:
                        val = float(raw_val)
                        if not math.isfinite(val):
                            errors.append(f"Non-finite coordinate {coord_name}='{raw_val}'.")
                        coords.append(val)
                    except ValueError:
                        errors.append(f"Non-numeric coordinate {coord_name}='{raw_val}'.")
                if len(coords) == 4:
                    bbox = coords

            annotations.append(
                ParsedAnnotation(
                    image_relative_path=img_rel,
                    annotation_file=label_rel,
                    split=split,
                    class_id=class_id,
                    class_name=class_name,
                    bbox=bbox,
                    bbox_is_normalized=True,
                    line_or_record_index=line_no,
                    raw_record={"raw_line": line},
                    parse_errors=errors,
                )
            )
        return annotations, False
