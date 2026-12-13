"""Detectors 5 & 6: Deterministic annotation validation and geometric anomaly heuristics."""

from typing import Dict, List, Tuple

from datagate.core.enums import Certainty, DatasetFormat, IssueCategory, Severity
from datagate.core.types import DetectorFinding, ImageInspectionResult
from datagate.detectors.base import BaseDetector, DetectorContext, DetectorResult


class AnnotationValidationDetector(BaseDetector):
    name = "annotation_validation"
    version = "1.0.0"
    category = IssueCategory.ANNOTATIONS
    description = (
        "Validates YOLO and COCO annotation structure, references, class IDs, "
        "empty labels, orphan files, and bounding-box coordinate boundaries."
    )

    def run(self, context: DetectorContext) -> DetectorResult:
        parsed = context.parsed_dataset
        if parsed.dataset_format == DatasetFormat.UNLABELLED:
            return DetectorResult(
                findings=[],
                summary={"skipped_reason": "Dataset configured as unlabelled."},
            )

        findings: List[DetectorFinding] = []
        counter = 0

        def next_id() -> str:
            nonlocal counter
            counter += 1
            return f"ANN-VAL-{counter:04d}"

        img_by_rel: Dict[str, ImageInspectionResult] = {img.relative_path: img for img in context.images}

        # 1. Structural / JSON malformed records
        for rec in parsed.malformed_records:
            context.cancellation_token.raise_if_cancelled()
            rec_type = rec.get("type", "malformed")
            severity = Severity.CRITICAL if rec_type in {"invalid_json", "invalid_coco_schema", "missing_coco_json"} else Severity.HIGH
            findings.append(
                DetectorFinding(
                    issue_id=next_id(),
                    detector_name=self.name,
                    detector_version=self.version,
                    category=self.category,
                    severity=severity,
                    certainty=Certainty.DETERMINISTIC,
                    title=f"Malformed annotation structure ({rec_type})",
                    description=f"{rec['file']}: {rec['error']}",
                    file_path=rec["file"],
                    evidence=rec,
                    why_flagged="Annotation schema or syntax validation failed.",
                    possible_consequences="Dataset parser or training framework will reject or misread annotations.",
                    recommended_next_step="Fix the JSON/annotation structure in the source annotation file.",
                )
            )

        # 2. Duplicate / conflicting COCO references
        for conflict in parsed.duplicate_or_conflicting_refs:
            context.cancellation_token.raise_if_cancelled()
            findings.append(
                DetectorFinding(
                    issue_id=next_id(),
                    detector_name=self.name,
                    detector_version=self.version,
                    category=self.category,
                    severity=Severity.HIGH,
                    certainty=Certainty.DETERMINISTIC,
                    title=f"Duplicate or conflicting reference ({conflict.get('type', 'conflict')})",
                    description=f"{conflict['file']}: {conflict['error']}",
                    file_path=conflict["file"],
                    evidence=conflict,
                    why_flagged="Duplicate IDs or conflicting category/image definitions found in COCO metadata.",
                    possible_consequences="ID collisions overwrite mappings silently or corrupt evaluation metrics.",
                    recommended_next_step="Deduplicate IDs and unify category definitions.",
                )
            )

        # 3. YOLO orphan & empty label files
        for orphan_rel in parsed.orphan_label_files:
            context.cancellation_token.raise_if_cancelled()
            findings.append(
                DetectorFinding(
                    issue_id=next_id(),
                    detector_name=self.name,
                    detector_version=self.version,
                    category=self.category,
                    severity=Severity.MEDIUM,
                    certainty=Certainty.DETERMINISTIC,
                    title="Orphan label file without matching image",
                    description=f"Label file '{orphan_rel}' has no corresponding image file.",
                    file_path=orphan_rel,
                    evidence={"label_file": orphan_rel},
                    why_flagged="No matching .jpg/.jpeg/.png/.webp image exists for this label file.",
                    possible_consequences="Indicates deleted/moved images or mismatched filenames between images/ and labels/.",
                    recommended_next_step="Restore the missing image or remove the orphan label file.",
                )
            )

        for empty_rel in parsed.empty_label_files:
            context.cancellation_token.raise_if_cancelled()
            findings.append(
                DetectorFinding(
                    issue_id=next_id(),
                    detector_name=self.name,
                    detector_version=self.version,
                    category=self.category,
                    severity=Severity.MEDIUM,
                    certainty=Certainty.REVIEW_RECOMMENDED,
                    title="Empty annotation label file",
                    description=f"Label file '{empty_rel}' contains 0 bounding boxes.",
                    file_path=empty_rel,
                    evidence={"label_file": empty_rel},
                    why_flagged="Label file exists on disk but has no annotation rows.",
                    possible_consequences=(
                        "If unintended, the image will be treated as having zero objects (hard negative). "
                        "If intended as a background-only image, confirm that is expected."
                    ),
                    recommended_next_step="Confirm whether this image is an intentional negative sample or missing labels.",
                )
            )

        # 4. COCO declared image width/height mismatch check (covers all referenced images,
        # even when annotations on that image contain errors or are empty).
        if parsed.dataset_format == DatasetFormat.COCO:
            decl_dims = parsed.metadata.get("declared_image_dimensions", {})
            for img_rel, decl in sorted(decl_dims.items()):
                img_info = img_by_rel.get(img_rel)
                if not img_info or not img_info.width or not img_info.height:
                    continue
                decl_w = decl.get("width")
                decl_h = decl.get("height")
                if (
                    isinstance(decl_w, int)
                    and isinstance(decl_h, int)
                    and (decl_w != img_info.width or decl_h != img_info.height)
                ):
                    findings.append(
                        DetectorFinding(
                            issue_id=next_id(),
                            detector_name=self.name,
                            detector_version=self.version,
                            category=self.category,
                            severity=Severity.HIGH,
                            certainty=Certainty.DETERMINISTIC,
                            title="COCO metadata dimensions mismatch actual image",
                            description=(
                                f"COCO declares {decl_w}x{decl_h} for '{img_info.relative_path}', "
                                f"but actual image on disk is {img_info.width}x{img_info.height}."
                            ),
                            file_path=img_info.relative_path,
                            split=decl.get("split") or img_info.split,
                            evidence={
                                "declared": [decl_w, decl_h],
                                "actual": [img_info.width, img_info.height],
                            },
                            why_flagged="Declared width/height in COCO JSON disagrees with decoded image dimensions.",
                            possible_consequences="Bounding boxes scaled against declared metadata will shift out of alignment.",
                            recommended_next_step="Re-sync COCO image width/height metadata with actual image files.",
                        )
                    )

        # 5. Per-annotation validation (syntax, class IDs, bounds, zero-area)
        invalid_boxes = 0
        unmapped_classes = 0

        for img_key, anns in parsed.annotations_by_image.items():
            context.cancellation_token.raise_if_cancelled()
            img_info = img_by_rel.get(img_key)

            for ann in anns:
                # Parse errors
                if ann.parse_errors:
                    findings.append(
                        DetectorFinding(
                            issue_id=next_id(),
                            detector_name=self.name,
                            detector_version=self.version,
                            category=self.category,
                            severity=Severity.HIGH,
                            certainty=Certainty.DETERMINISTIC,
                            title="Invalid annotation record syntax",
                            description=(
                                f"{ann.annotation_file} (record/line {ann.line_or_record_index}): "
                                + "; ".join(ann.parse_errors)
                            ),
                            file_path=ann.image_relative_path or ann.annotation_file,
                            split=ann.split,
                            class_name=ann.class_name,
                            evidence={
                                "annotation_file": ann.annotation_file,
                                "line_or_record": ann.line_or_record_index,
                                "errors": ann.parse_errors,
                                "raw": ann.raw_record,
                            },
                            why_flagged="Annotation line or JSON entry failed format/type parsing.",
                            possible_consequences="Training scripts will crash or skip damaged records.",
                            recommended_next_step="Correct the malformed annotation line/object.",
                        )
                    )

                # Negative or unmapped class_id
                if not ann.parse_errors and ann.class_id is not None:
                    if ann.class_id < 0:
                        unmapped_classes += 1
                        findings.append(
                            DetectorFinding(
                                issue_id=next_id(),
                                detector_name=self.name,
                                detector_version=self.version,
                                category=self.category,
                                severity=Severity.CRITICAL,
                                certainty=Certainty.DETERMINISTIC,
                                title="Negative class ID in annotation",
                                description=(
                                    f"Negative class_id={ann.class_id} in '{ann.annotation_file}' "
                                    f"(line/id {ann.line_or_record_index})."
                                ),
                                file_path=ann.image_relative_path or ann.annotation_file,
                                split=ann.split,
                                evidence={"class_id": ann.class_id, "annotation_file": ann.annotation_file},
                                why_flagged="Class IDs must be non-negative integers.",
                                possible_consequences="Causes indexing/CUDA out-of-bounds errors in object detectors.",
                                recommended_next_step="Replace with a valid class ID.",
                            )
                        )
                    elif parsed.class_names and ann.class_id not in parsed.class_names:
                        unmapped_classes += 1
                        findings.append(
                            DetectorFinding(
                                issue_id=next_id(),
                                detector_name=self.name,
                                detector_version=self.version,
                                category=self.category,
                                severity=Severity.HIGH,
                                certainty=Certainty.DETERMINISTIC,
                                title="Unmapped class ID not in dataset class mapping",
                                description=(
                                    f"Annotation uses class_id={ann.class_id}, which is absent from the "
                                    f"configured/discovered class mapping ({len(parsed.class_names)} classes)."
                                ),
                                file_path=ann.image_relative_path or ann.annotation_file,
                                split=ann.split,
                                evidence={
                                    "class_id": ann.class_id,
                                    "known_class_ids": sorted(parsed.class_names.keys()),
                                    "annotation_file": ann.annotation_file,
                                },
                                why_flagged="Annotation references a class ID missing from data.yaml/classes.txt/categories.",
                                possible_consequences="Training will crash on label out-of-range or drop predictions.",
                                recommended_next_step="Update class mapping or fix the stray class ID.",
                            )
                        )

                # Bounding-box range & zero-area validation
                if len(ann.bbox) == 4:
                    if ann.bbox_is_normalized:
                        xc, yc, bw, bh = ann.bbox
                        if bw <= 0.0 or bh <= 0.0:
                            invalid_boxes += 1
                            findings.append(
                                DetectorFinding(
                                    issue_id=next_id(),
                                    detector_name=self.name,
                                    detector_version=self.version,
                                    category=self.category,
                                    severity=Severity.CRITICAL,
                                    certainty=Certainty.DETERMINISTIC,
                                    title="Zero-area or negative-dimension YOLO bounding box",
                                    description=(
                                        f"Bounding box in '{ann.annotation_file}' line {ann.line_or_record_index} "
                                        f"has width={bw}, height={bh}."
                                    ),
                                    file_path=ann.image_relative_path or ann.annotation_file,
                                    split=ann.split,
                                    class_name=ann.class_name,
                                    evidence={"bbox": ann.bbox, "line": ann.line_or_record_index},
                                    why_flagged="Bounding-box width or height is <= 0.",
                                    possible_consequences="Zero/negative box area causes NaN losses (CIoU/GIoU) during training.",
                                    recommended_next_step="Remove or re-label the degenerate bounding box.",
                                )
                            )
                        elif not (0.0 <= xc <= 1.0 and 0.0 <= yc <= 1.0 and 0.0 < bw <= 1.0 and 0.0 < bh <= 1.0):
                            invalid_boxes += 1
                            findings.append(
                                DetectorFinding(
                                    issue_id=next_id(),
                                    detector_name=self.name,
                                    detector_version=self.version,
                                    category=self.category,
                                    severity=Severity.HIGH,
                                    certainty=Certainty.DETERMINISTIC,
                                    title="Out-of-range YOLO normalized coordinates",
                                    description=(
                                        f"Coordinates {ann.bbox} in '{ann.annotation_file}' line "
                                        f"{ann.line_or_record_index} fall outside [0, 1]."
                                    ),
                                    file_path=ann.image_relative_path or ann.annotation_file,
                                    split=ann.split,
                                    class_name=ann.class_name,
                                    evidence={"bbox": ann.bbox, "line": ann.line_or_record_index},
                                    why_flagged="Normalized YOLO coordinates must lie inside [0.0, 1.0].",
                                    possible_consequences="Indicates unnormalized pixel coords or annotation corruption.",
                                    recommended_next_step="Normalize coordinates by image dimensions or correct the box.",
                                )
                            )
                        else:
                            eps = 1e-4
                            x1, y1 = xc - bw / 2.0, yc - bh / 2.0
                            x2, y2 = xc + bw / 2.0, yc + bh / 2.0
                            if x1 < -eps or y1 < -eps or x2 > 1.0 + eps or y2 > 1.0 + eps:
                                invalid_boxes += 1
                                findings.append(
                                    DetectorFinding(
                                        issue_id=next_id(),
                                        detector_name=self.name,
                                        detector_version=self.version,
                                        category=self.category,
                                        severity=Severity.MEDIUM,
                                        certainty=Certainty.DETERMINISTIC,
                                        title="YOLO bounding box extends outside image borders",
                                        description=(
                                            f"Box corners [{x1:.4f}, {y1:.4f}, {x2:.4f}, {y2:.4f}] in "
                                            f"'{ann.annotation_file}' line {ann.line_or_record_index} exceed [0, 1]."
                                        ),
                                        file_path=ann.image_relative_path or ann.annotation_file,
                                        split=ann.split,
                                        class_name=ann.class_name,
                                        evidence={
                                            "bbox_xywh": ann.bbox,
                                            "corners_xyxy": [round(v, 4) for v in (x1, y1, x2, y2)],
                                        },
                                        why_flagged="Center +/- half-size exceeds normalized [0, 1] image canvas.",
                                        possible_consequences="Boxes may need clamping to [0, 1] before cropping or augmentation.",
                                        recommended_next_step="Clamp or re-adjust the bounding box inside image bounds.",
                                    )
                                )
                    else:
                        # COCO pixel bbox [x, y, w, h]
                        x, y, bw, bh = ann.bbox
                        if bw <= 0.0 or bh <= 0.0:
                            invalid_boxes += 1
                            findings.append(
                                DetectorFinding(
                                    issue_id=next_id(),
                                    detector_name=self.name,
                                    detector_version=self.version,
                                    category=self.category,
                                    severity=Severity.CRITICAL,
                                    certainty=Certainty.DETERMINISTIC,
                                    title="Zero-area or negative-dimension COCO bounding box",
                                    description=(
                                        f"COCO annotation id={ann.line_or_record_index} on '{img_key}' "
                                        f"has width={bw}, height={bh}."
                                    ),
                                    file_path=ann.image_relative_path or ann.annotation_file,
                                    split=ann.split,
                                    class_name=ann.class_name,
                                    evidence={"bbox": ann.bbox, "annotation_id": ann.line_or_record_index},
                                    why_flagged="COCO bounding-box width or height is <= 0.",
                                    possible_consequences="Invalid boxes break training loss calculations and COCOeval.",
                                    recommended_next_step="Remove or repair the zero-area annotation.",
                                )
                            )
                        elif x < 0.0 or y < 0.0 or (
                            img_info and img_info.width and img_info.height and (x + bw > img_info.width + 0.5 or y + bh > img_info.height + 0.5)
                        ):
                            invalid_boxes += 1
                            findings.append(
                                DetectorFinding(
                                    issue_id=next_id(),
                                    detector_name=self.name,
                                    detector_version=self.version,
                                    category=self.category,
                                    severity=Severity.HIGH,
                                    certainty=Certainty.DETERMINISTIC,
                                    title="COCO bounding box extends outside image bounds",
                                    description=(
                                        f"COCO bbox {ann.bbox} on '{img_key}' exceeds image boundaries "
                                        f"({img_info.width if img_info else '?'}x{img_info.height if img_info else '?'})."
                                    ),
                                    file_path=ann.image_relative_path or ann.annotation_file,
                                    split=ann.split,
                                    class_name=ann.class_name,
                                    evidence={
                                        "bbox": ann.bbox,
                                        "image_size": [img_info.width, img_info.height] if img_info else None,
                                        "annotation_id": ann.line_or_record_index,
                                    },
                                    why_flagged="Negative origin or right/bottom coordinate exceeds image pixel dimensions.",
                                    possible_consequences="Coordinate clipping or indexing errors during training/augmentation.",
                                    recommended_next_step="Clamp coordinates to [0, width] and [0, height] or inspect label alignment.",
                                )
                            )

        return DetectorResult(
            findings=findings,
            summary={
                "total_annotations_checked": parsed.total_annotations,
                "invalid_boxes": invalid_boxes,
                "unmapped_classes": unmapped_classes,
                "orphan_label_files": len(parsed.orphan_label_files),
                "empty_label_files": len(parsed.empty_label_files),
            },
        )


class AnnotationAnomalyDetector(BaseDetector):
    name = "annotation_anomaly"
    version = "1.0.0"
    category = IssueCategory.ANNOTATIONS
    description = (
        "Flags geometric annotation anomalies (tiny boxes, full-frame boxes, duplicate boxes, "
        "area inconsistencies) as review recommendations."
    )

    def run(self, context: DetectorContext) -> DetectorResult:
        parsed = context.parsed_dataset
        if parsed.dataset_format == DatasetFormat.UNLABELLED:
            return DetectorResult(findings=[], summary={"skipped_reason": "Unlabelled dataset."})

        findings: List[DetectorFinding] = []
        counter = 0

        def next_id() -> str:
            nonlocal counter
            counter += 1
            return f"ANN-ANO-{counter:04d}"

        img_by_rel = {img.relative_path: img for img in context.images}
        tiny_count = 0
        huge_count = 0
        dup_box_count = 0

        for img_key, anns in parsed.annotations_by_image.items():
            context.cancellation_token.raise_if_cancelled()
            img_info = img_by_rel.get(img_key)
            seen_boxes: List[Tuple[int, Tuple[float, float, float, float]]] = []

            for ann in anns:
                if ann.parse_errors or len(ann.bbox) != 4:
                    continue

                if ann.bbox_is_normalized:
                    xc, yc, bw, bh = ann.bbox
                    if bw <= 0 or bh <= 0:
                        continue
                    area_ratio = bw * bh
                    norm_tuple = (round(xc, 4), round(yc, 4), round(bw, 4), round(bh, 4))
                else:
                    if not img_info or not img_info.width or not img_info.height:
                        continue
                    x, y, bw, bh = ann.bbox
                    if bw <= 0 or bh <= 0:
                        continue
                    img_area = float(img_info.width * img_info.height)
                    area_ratio = (bw * bh) / img_area if img_area > 0 else 0.0
                    norm_tuple = (
                        round(x / img_info.width, 4),
                        round(y / img_info.height, 4),
                        round(bw / img_info.width, 4),
                        round(bh / img_info.height, 4),
                    )

                    # COCO declared area vs bbox area consistency check
                    decl_area = ann.raw_record.get("area")
                    if isinstance(decl_area, (int, float)) and (bw * bh) > 16.0:
                        if decl_area <= 0 or decl_area > (bw * bh) * 1.25:
                            findings.append(
                                DetectorFinding(
                                    issue_id=next_id(),
                                    detector_name=self.name,
                                    detector_version=self.version,
                                    category=self.category,
                                    severity=Severity.MEDIUM,
                                    certainty=Certainty.HEURISTIC,
                                    title="COCO area metadata inconsistent with bounding box",
                                    description=(
                                        f"COCO annotation id={ann.line_or_record_index} on '{img_key}' declares "
                                        f"area={decl_area:.1f}, while bbox w*h={bw * bh:.1f}."
                                    ),
                                    file_path=ann.image_relative_path or ann.annotation_file,
                                    split=ann.split,
                                    class_name=ann.class_name,
                                    evidence={
                                        "declared_area": decl_area,
                                        "bbox_area": round(bw * bh, 2),
                                        "bbox": ann.bbox,
                                    },
                                    why_flagged="Declared COCO area is <= 0 or exceeds 125% of bounding-box area.",
                                    possible_consequences="COCO evaluation small/medium/large AP buckets depend on area.",
                                    recommended_next_step="Verify polygon/bbox area computation in your COCO exporter.",
                                )
                            )

                if area_ratio < context.config.min_bbox_area_ratio:
                    tiny_count += 1
                    findings.append(
                        DetectorFinding(
                            issue_id=next_id(),
                            detector_name=self.name,
                            detector_version=self.version,
                            category=self.category,
                            severity=Severity.LOW,
                            certainty=Certainty.REVIEW_RECOMMENDED,
                            title="Extremely small bounding box (review recommended)",
                            description=(
                                f"Bounding box on '{img_key}' covers {area_ratio * 100:.4f}% of image area "
                                f"(below {context.config.min_bbox_area_ratio * 100:.4f}%)."
                            ),
                            file_path=ann.image_relative_path or ann.annotation_file,
                            split=ann.split,
                            class_name=ann.class_name,
                            evidence={
                                "area_ratio": round(area_ratio, 6),
                                "min_bbox_area_ratio": context.config.min_bbox_area_ratio,
                                "bbox": ann.bbox,
                            },
                            why_flagged="Box area ratio is unusually tiny and may be an accidental click or sub-pixel noise.",
                            possible_consequences="Tiny boxes can dominate anchor-matching noise or fail resizing downsamples.",
                            recommended_next_step="Review the box visually; keep only if small distant objects are valid targets.",
                        )
                    )
                elif area_ratio > context.config.max_bbox_area_ratio:
                    huge_count += 1
                    findings.append(
                        DetectorFinding(
                            issue_id=next_id(),
                            detector_name=self.name,
                            detector_version=self.version,
                            category=self.category,
                            severity=Severity.LOW,
                            certainty=Certainty.REVIEW_RECOMMENDED,
                            title="Suspiciously large near-full-frame bounding box",
                            description=(
                                f"Bounding box on '{img_key}' covers {area_ratio * 100:.1f}% of image area "
                                f"(above {context.config.max_bbox_area_ratio * 100:.1f}%)."
                            ),
                            file_path=ann.image_relative_path or ann.annotation_file,
                            split=ann.split,
                            class_name=ann.class_name,
                            evidence={
                                "area_ratio": round(area_ratio, 4),
                                "max_bbox_area_ratio": context.config.max_bbox_area_ratio,
                                "bbox": ann.bbox,
                            },
                            why_flagged="Box spans nearly the entire frame.",
                            possible_consequences="Could reflect close-up framing (valid) or an inverted/whole-image label mistake.",
                            recommended_next_step="Inspect image preview to verify the object genuinely fills the frame.",
                        )
                    )

                # Duplicate identical box on same image
                if ann.class_id is not None:
                    sig = (ann.class_id, norm_tuple)
                    if sig in seen_boxes:
                        dup_box_count += 1
                        findings.append(
                            DetectorFinding(
                                issue_id=next_id(),
                                detector_name=self.name,
                                detector_version=self.version,
                                category=self.category,
                                severity=Severity.MEDIUM,
                                certainty=Certainty.REVIEW_RECOMMENDED,
                                title="Duplicate bounding box annotation on same image",
                                description=(
                                    f"Identical class_id={ann.class_id} and bbox {ann.bbox} appears multiple times "
                                    f"on '{img_key}'."
                                ),
                                file_path=ann.image_relative_path or ann.annotation_file,
                                split=ann.split,
                                class_name=ann.class_name,
                                evidence={"class_id": ann.class_id, "bbox": ann.bbox},
                                why_flagged="Multiple identical class+coordinate boxes exist on the same image.",
                                possible_consequences="Penalizes confidence/NMS calibration and skews object counts.",
                                recommended_next_step="Deduplicate overlapping identical annotations.",
                            )
                        )
                    else:
                        seen_boxes.append(sig)

        return DetectorResult(
            findings=findings,
            summary={
                "tiny_boxes_flagged": tiny_count,
                "huge_boxes_flagged": huge_count,
                "duplicate_boxes_flagged": dup_box_count,
            },
        )
