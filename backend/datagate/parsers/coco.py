"""COCO object-detection JSON parser."""

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from datagate.core.enums import DatasetFormat
from datagate.core.exceptions import SecurityValidationError
from datagate.core.progress import CancellationToken
from datagate.core.types import DiscoveredFile, ParsedAnnotation, ParsedDataset, ScanConfigData
from datagate.parsers.base import DatasetFormatParser
from datagate.security.paths import check_symlink_within_root, contains_traversal_segment, safe_resolve_within

MAX_COCO_JSON_BYTES = 256 * 1024 * 1024  # 256 MB safety guard


def _infer_split_from_json_path(json_rel: str) -> str:
    lower = json_rel.lower()
    for part in Path(lower).parts:
        if part in {"train", "training"}:
            return "train"
        if part in {"val", "valid", "validation"}:
            return "val"
        if part in {"test", "testing"}:
            return "test"
    for candidate in ("train", "valid", "val", "test"):
        if candidate in Path(lower).stem:
            return "val" if candidate == "valid" else candidate
    return "unspecified"


def _find_coco_json_files(root: Path, config: ScanConfigData) -> List[Tuple[str, Path]]:
    """Locate user-configured or standard COCO annotation JSON files safely."""
    found: List[Tuple[str, Path]] = []
    if config.coco_annotation_files:
        for rel in config.coco_annotation_files:
            try:
                resolved = safe_resolve_within(root, rel)
                found.append((resolved.relative_to(root).as_posix(), resolved))
            except SecurityValidationError:
                found.append((rel, root / rel))
        return found

    for item in sorted(root.rglob("*.json")):
        if check_symlink_within_root(item, root) is not None:
            continue
        if not item.is_file():
            continue
        rel = item.relative_to(root).as_posix()
        # Skip package/tool metadata json if present
        if item.name.lower() in {"package.json", "tsconfig.json"}:
            continue
        found.append((rel, item))
    return found


class CocoDatasetParser(DatasetFormatParser):
    """Parses COCO object-detection JSON files and maps annotations onto discovered images."""

    format = DatasetFormat.COCO

    def parse(
        self,
        root: Path,
        discovered_images: List[DiscoveredFile],
        config: ScanConfigData,
        cancellation_token: CancellationToken,
    ) -> ParsedDataset:
        parsed = ParsedDataset(dataset_format=DatasetFormat.COCO)
        json_files = _find_coco_json_files(root, config)

        if not json_files:
            parsed.malformed_records.append(
                {
                    "file": "(dataset root)",
                    "error": "No COCO annotation JSON files were found in the dataset directory.",
                    "type": "missing_coco_json",
                }
            )
            for img in discovered_images:
                if img.is_supported_image:
                    parsed.images_without_labels.append(img.relative_path)
            return parsed

        # Build lookup maps for discovered disk images
        disk_by_rel: Dict[str, DiscoveredFile] = {
            img.relative_path: img for img in discovered_images if img.is_supported_image
        }
        disk_by_lower_rel: Dict[str, str] = {k.lower(): k for k in disk_by_rel}
        disk_by_split_name: Dict[Tuple[str, str], List[str]] = {}
        disk_by_basename: Dict[str, List[str]] = {}
        for rel, img in disk_by_rel.items():
            name_lower = Path(rel).name.lower()
            disk_by_split_name.setdefault((img.split, name_lower), []).append(rel)
            disk_by_basename.setdefault(name_lower, []).append(rel)

        referenced_disk_images: Set[str] = set()
        images_with_annotations: Set[str] = set()

        for json_rel, json_path in json_files:
            cancellation_token.raise_if_cancelled()
            self._parse_single_coco_file(
                root=root,
                json_rel=json_rel,
                json_path=json_path,
                disk_by_rel=disk_by_rel,
                disk_by_lower_rel=disk_by_lower_rel,
                disk_by_split_name=disk_by_split_name,
                disk_by_basename=disk_by_basename,
                referenced_disk_images=referenced_disk_images,
                images_with_annotations=images_with_annotations,
                parsed=parsed,
                cancellation_token=cancellation_token,
            )

        for img_rel in sorted(disk_by_rel):
            if img_rel not in referenced_disk_images or img_rel not in images_with_annotations:
                parsed.images_without_labels.append(img_rel)

        parsed.metadata = {
            "coco_files_parsed": [rel for rel, _ in json_files],
            "referenced_images_count": len(referenced_disk_images),
            "missing_referenced_images_count": len(parsed.missing_referenced_images),
            "malformed_records_count": len(parsed.malformed_records),
            "duplicate_or_conflicting_refs_count": len(parsed.duplicate_or_conflicting_refs),
            "declared_image_dimensions": parsed.metadata.get("declared_image_dimensions", {}),
        }
        return parsed

    def _parse_single_coco_file(
        self,
        root: Path,
        json_rel: str,
        json_path: Path,
        disk_by_rel: Dict[str, DiscoveredFile],
        disk_by_lower_rel: Dict[str, str],
        disk_by_split_name: Dict[Tuple[str, str], List[str]],
        disk_by_basename: Dict[str, List[str]],
        referenced_disk_images: Set[str],
        images_with_annotations: Set[str],
        parsed: ParsedDataset,
        cancellation_token: CancellationToken,
    ) -> None:
        symlink_err = check_symlink_within_root(json_path, root)
        if symlink_err:
            parsed.malformed_records.append(
                {"file": json_rel, "error": symlink_err, "type": "unsafe_json_path"}
            )
            return

        try:
            size_bytes = json_path.stat().st_size
            if size_bytes > MAX_COCO_JSON_BYTES:
                parsed.malformed_records.append(
                    {
                        "file": json_rel,
                        "error": f"COCO JSON exceeds safe limit ({size_bytes} bytes > {MAX_COCO_JSON_BYTES}).",
                        "type": "oversized_json",
                    }
                )
                return
            raw_text = json_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            parsed.malformed_records.append(
                {"file": json_rel, "error": f"Failed to read COCO JSON: {exc}", "type": "read_error"}
            )
            return

        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            parsed.malformed_records.append(
                {
                    "file": json_rel,
                    "error": f"Invalid JSON syntax at line {exc.lineno}, column {exc.colno}: {exc.msg}",
                    "type": "invalid_json",
                }
            )
            return

        if not isinstance(payload, dict):
            parsed.malformed_records.append(
                {
                    "file": json_rel,
                    "error": f"COCO root must be a JSON object, got {type(payload).__name__}.",
                    "type": "invalid_coco_schema",
                }
            )
            return

        for key in ("images", "annotations", "categories"):
            if key not in payload:
                parsed.malformed_records.append(
                    {
                        "file": json_rel,
                        "error": f"Missing required COCO top-level key '{key}'.",
                        "type": "missing_coco_key",
                    }
                )
            elif not isinstance(payload[key], list):
                parsed.malformed_records.append(
                    {
                        "file": json_rel,
                        "error": f"COCO key '{key}' must be a list, got {type(payload[key]).__name__}.",
                        "type": "invalid_coco_key_type",
                    }
                )

        categories_raw = payload.get("categories") if isinstance(payload.get("categories"), list) else []
        images_raw = payload.get("images") if isinstance(payload.get("images"), list) else []
        annotations_raw = (
            payload.get("annotations") if isinstance(payload.get("annotations"), list) else []
        )

        # Parse categories
        local_categories: Dict[int, str] = {}
        seen_cat_ids: Set[int] = set()
        for idx, cat in enumerate(categories_raw):
            if not isinstance(cat, dict):
                parsed.malformed_records.append(
                    {
                        "file": json_rel,
                        "error": f"Category entry #{idx} is not an object.",
                        "type": "invalid_category_entry",
                    }
                )
                continue
            cat_id = cat.get("id")
            cat_name = cat.get("name")
            if not isinstance(cat_id, int) or isinstance(cat_id, bool):
                parsed.malformed_records.append(
                    {
                        "file": json_rel,
                        "error": f"Category entry #{idx} has invalid id '{cat_id}'.",
                        "type": "invalid_category_id",
                    }
                )
                continue
            if cat_id in seen_cat_ids:
                parsed.duplicate_or_conflicting_refs.append(
                    {
                        "file": json_rel,
                        "error": f"Duplicate category id {cat_id} ('{cat_name}').",
                        "type": "duplicate_category_id",
                    }
                )
            seen_cat_ids.add(cat_id)
            label = str(cat_name) if cat_name is not None else f"class_{cat_id}"
            local_categories[cat_id] = label
            if cat_id in parsed.class_names and parsed.class_names[cat_id] != label:
                parsed.duplicate_or_conflicting_refs.append(
                    {
                        "file": json_rel,
                        "error": (
                            f"Conflicting category name for id {cat_id}: "
                            f"'{parsed.class_names[cat_id]}' vs '{label}'."
                        ),
                        "type": "conflicting_category_name",
                    }
                )
            parsed.class_names.setdefault(cat_id, label)

        # Parse images
        json_parent_rel = Path(json_rel).parent.as_posix()
        inferred_split = _infer_split_from_json_path(json_rel)
        image_lookup: Dict[int, Dict[str, Any]] = {}
        seen_file_names: Dict[str, int] = {}

        for idx, img_entry in enumerate(images_raw):
            cancellation_token.raise_if_cancelled()
            if not isinstance(img_entry, dict):
                parsed.malformed_records.append(
                    {
                        "file": json_rel,
                        "error": f"Image entry #{idx} is not an object.",
                        "type": "invalid_image_entry",
                    }
                )
                continue

            img_id = img_entry.get("id")
            file_name = img_entry.get("file_name")
            if not isinstance(img_id, int) or isinstance(img_id, bool):
                parsed.malformed_records.append(
                    {
                        "file": json_rel,
                        "error": f"Image entry #{idx} has invalid id '{img_id}'.",
                        "type": "invalid_image_id",
                    }
                )
                continue

            if img_id in image_lookup:
                parsed.duplicate_or_conflicting_refs.append(
                    {
                        "file": json_rel,
                        "error": f"Duplicate image id {img_id} in COCO images array.",
                        "type": "duplicate_image_id",
                    }
                )
                continue

            if not isinstance(file_name, str) or not file_name.strip():
                parsed.malformed_records.append(
                    {
                        "file": json_rel,
                        "error": f"Image id {img_id} has missing or empty file_name.",
                        "type": "missing_image_filename",
                    }
                )
                continue

            if contains_traversal_segment(file_name):
                parsed.malformed_records.append(
                    {
                        "file": json_rel,
                        "error": f"Image id {img_id} contains unsafe path traversal in file_name '{file_name}'.",
                        "type": "unsafe_image_filename",
                    }
                )
                continue

            norm_fn = file_name.replace("\\", "/").lstrip("./")
            if norm_fn in seen_file_names and seen_file_names[norm_fn] != img_id:
                parsed.duplicate_or_conflicting_refs.append(
                    {
                        "file": json_rel,
                        "error": (
                            f"Duplicate file_name '{file_name}' assigned to multiple image IDs "
                            f"({seen_file_names[norm_fn]} and {img_id})."
                        ),
                        "type": "duplicate_image_filename",
                    }
                )
            seen_file_names[norm_fn] = img_id

            resolved_rel = self._resolve_coco_image_rel(
                norm_fn=norm_fn,
                json_parent_rel=json_parent_rel,
                inferred_split=inferred_split,
                disk_by_rel=disk_by_rel,
                disk_by_lower_rel=disk_by_lower_rel,
                disk_by_split_name=disk_by_split_name,
                disk_by_basename=disk_by_basename,
            )

            declared_w = img_entry.get("width")
            declared_h = img_entry.get("height")
            if resolved_rel is None:
                parsed.missing_referenced_images.append(
                    {
                        "file": json_rel,
                        "image_id": img_id,
                        "file_name": file_name,
                        "split": inferred_split,
                    }
                )
            else:
                referenced_disk_images.add(resolved_rel)
                parsed.annotations_by_image.setdefault(resolved_rel, [])
                if isinstance(declared_w, int) and isinstance(declared_h, int):
                    decl_map = parsed.metadata.setdefault("declared_image_dimensions", {})
                    decl_map[resolved_rel] = {
                        "width": declared_w,
                        "height": declared_h,
                        "split": disk_by_rel[resolved_rel].split if resolved_rel in disk_by_rel else inferred_split,
                    }

            image_lookup[img_id] = {
                "resolved_rel": resolved_rel,
                "file_name": file_name,
                "split": (
                    disk_by_rel[resolved_rel].split
                    if resolved_rel and resolved_rel in disk_by_rel
                    else inferred_split
                ),
                "width": declared_w,
                "height": declared_h,
            }

        if not annotations_raw and images_raw:
            parsed.malformed_records.append(
                {
                    "file": json_rel,
                    "error": "COCO annotations list is empty even though images are defined.",
                    "type": "empty_annotations_array",
                }
            )

        seen_ann_ids: Set[int] = set()
        for idx, ann in enumerate(annotations_raw):
            cancellation_token.raise_if_cancelled()
            if not isinstance(ann, dict):
                parsed.malformed_records.append(
                    {
                        "file": json_rel,
                        "error": f"Annotation entry #{idx} is not an object.",
                        "type": "invalid_annotation_entry",
                    }
                )
                continue

            ann_id = ann.get("id")
            if isinstance(ann_id, int) and not isinstance(ann_id, bool):
                if ann_id in seen_ann_ids:
                    parsed.duplicate_or_conflicting_refs.append(
                        {
                            "file": json_rel,
                            "error": f"Duplicate annotation id {ann_id}.",
                            "type": "duplicate_annotation_id",
                        }
                    )
                seen_ann_ids.add(ann_id)

            img_id = ann.get("image_id")
            cat_id = ann.get("category_id")
            errors: List[str] = []

            if not isinstance(img_id, int) or isinstance(img_id, bool) or img_id not in image_lookup:
                parsed.malformed_records.append(
                    {
                        "file": json_rel,
                        "error": f"Annotation #{idx} (id={ann_id}) references missing image_id={img_id}.",
                        "type": "dangling_image_ref",
                    }
                )
                continue

            img_meta = image_lookup[img_id]
            resolved_rel = img_meta["resolved_rel"]
            split = img_meta["split"]

            cat_name: Optional[str] = None
            if not isinstance(cat_id, int) or isinstance(cat_id, bool):
                errors.append(f"Invalid category_id '{cat_id}'.")
            elif cat_id not in local_categories:
                errors.append(f"category_id={cat_id} does not exist in COCO categories list.")
            else:
                cat_name = local_categories[cat_id]

            raw_bbox = ann.get("bbox")
            bbox_values: List[float] = []
            if not isinstance(raw_bbox, list) or len(raw_bbox) != 4:
                errors.append(f"COCO bbox must be [x, y, width, height], got {raw_bbox!r}.")
            else:
                for coord_name, val in zip(("x", "y", "w", "h"), raw_bbox):
                    if isinstance(val, bool) or not isinstance(val, (int, float)):
                        errors.append(f"Non-numeric bbox component {coord_name}={val!r}.")
                    elif not math.isfinite(float(val)):
                        errors.append(f"Non-finite bbox component {coord_name}={val!r}.")
                    else:
                        bbox_values.append(float(val))

            raw_area = ann.get("area")
            if raw_area is not None:
                if isinstance(raw_area, bool) or not isinstance(raw_area, (int, float)):
                    errors.append(f"Invalid non-numeric area '{raw_area}'.")
                elif not math.isfinite(float(raw_area)) or float(raw_area) < 0:
                    errors.append(f"Negative or non-finite area '{raw_area}'.")

            target_key = resolved_rel or f"__missing__:{img_meta['file_name']}"
            if resolved_rel is not None:
                images_with_annotations.add(resolved_rel)

            parsed.annotations_by_image.setdefault(target_key, []).append(
                ParsedAnnotation(
                    image_relative_path=resolved_rel,
                    annotation_file=json_rel,
                    split=split,
                    class_id=cat_id if isinstance(cat_id, int) else None,
                    class_name=cat_name,
                    bbox=bbox_values,
                    bbox_is_normalized=False,  # COCO uses absolute pixel coordinates [x, y, w, h]
                    line_or_record_index=ann_id if isinstance(ann_id, int) else idx,
                    raw_record={
                        "annotation_id": ann_id,
                        "image_id": img_id,
                        "declared_image_width": img_meta["width"],
                        "declared_image_height": img_meta["height"],
                        "area": raw_area,
                    },
                    parse_errors=errors,
                )
            )
            parsed.total_annotations += 1

    @staticmethod
    def _resolve_coco_image_rel(
        norm_fn: str,
        json_parent_rel: str,
        inferred_split: str,
        disk_by_rel: Dict[str, DiscoveredFile],
        disk_by_lower_rel: Dict[str, str],
        disk_by_split_name: Dict[Tuple[str, str], List[str]],
        disk_by_basename: Dict[str, List[str]],
    ) -> Optional[str]:
        candidates = [norm_fn]
        if json_parent_rel and json_parent_rel != ".":
            candidates.append(f"{json_parent_rel}/{norm_fn}")
        candidates.append(f"images/{norm_fn}")
        if inferred_split != "unspecified":
            candidates.append(f"{inferred_split}/{norm_fn}")
            candidates.append(f"images/{inferred_split}/{norm_fn}")
            candidates.append(f"{inferred_split}/images/{norm_fn}")

        for cand in candidates:
            if cand in disk_by_rel:
                return cand
            lower_match = disk_by_lower_rel.get(cand.lower())
            if lower_match:
                return lower_match

        basename = Path(norm_fn).name.lower()
        split_matches = disk_by_split_name.get((inferred_split, basename), [])
        if len(split_matches) == 1:
            return split_matches[0]

        base_matches = disk_by_basename.get(basename, [])
        if len(base_matches) == 1:
            return base_matches[0]
        return None
