"""Detector 1: File integrity, corrupted images, unsafe/unsupported files, and missing references."""

from datagate.core.enums import Certainty, DatasetFormat, IssueCategory, Severity
from datagate.core.types import DetectorFinding
from datagate.detectors.base import BaseDetector, DetectorContext, DetectorResult


class FileIntegrityDetector(BaseDetector):
    name = "file_integrity"
    version = "1.0.0"
    category = IssueCategory.FILE_INTEGRITY
    description = (
        "Detects zero-byte files, corrupted image bitstreams, invalid dimensions, "
        "oversized files, unsupported extensions, unsafe symlinks, and missing references."
    )

    def run(self, context: DetectorContext) -> DetectorResult:
        findings: list[DetectorFinding] = []
        counter = 0

        def next_id() -> str:
            nonlocal counter
            counter += 1
            return f"INT-{counter:04d}"

        corrupted_count = 0
        oversized_count = 0
        zero_byte_count = 0

        # 1. Case-colliding / duplicate relative paths
        for disc in context.discovered_files:
            context.cancellation_token.raise_if_cancelled()
            if disc.symlink_error:
                findings.append(
                    DetectorFinding(
                        issue_id=next_id(),
                        detector_name=self.name,
                        detector_version=self.version,
                        category=self.category,
                        severity=Severity.HIGH,
                        certainty=Certainty.DETERMINISTIC,
                        title="Case-colliding duplicate file path",
                        description=(
                            f"Path '{disc.relative_path}' collides with another path when normalized "
                            "case-insensitively (unsafe across Windows and Linux)."
                        ),
                        file_path=disc.relative_path,
                        split=disc.split,
                        evidence={"relative_path": disc.relative_path, "reason": disc.symlink_error},
                        why_flagged="Case-insensitive filesystem path collision detected.",
                        possible_consequences=(
                            "Copying or extracting the dataset across Linux and Windows environments "
                            "can overwrite images or cause label mismatches."
                        ),
                        recommended_next_step="Rename one of the colliding files to a unique path.",
                    )
                )

        # 2. Image integrity inspection failures
        max_bytes = context.config.max_file_size_mb * 1024 * 1024
        for img in context.images:
            context.cancellation_token.raise_if_cancelled()
            if img.file_size_bytes == 0:
                zero_byte_count += 1
                findings.append(
                    DetectorFinding(
                        issue_id=next_id(),
                        detector_name=self.name,
                        detector_version=self.version,
                        category=self.category,
                        severity=Severity.CRITICAL,
                        certainty=Certainty.DETERMINISTIC,
                        title="Zero-byte image file",
                        description=f"Image '{img.relative_path}' contains 0 bytes and cannot be decoded.",
                        file_path=img.relative_path,
                        split=img.split,
                        evidence={"file_size_bytes": 0, "extension": img.extension},
                        why_flagged="File size is exactly 0 bytes.",
                        possible_consequences="Data loaders will throw I/O or image decoding exceptions during training.",
                        recommended_next_step="Remove the empty file and its matching annotation, or restore the valid image.",
                    )
                )
            elif img.is_corrupted:
                corrupted_count += 1
                findings.append(
                    DetectorFinding(
                        issue_id=next_id(),
                        detector_name=self.name,
                        detector_version=self.version,
                        category=self.category,
                        severity=Severity.CRITICAL,
                        certainty=Certainty.DETERMINISTIC,
                        title="Corrupted or unreadable image file",
                        description=(
                            f"Image '{img.relative_path}' failed integrity decoding: "
                            f"{img.corruption_reason or 'unknown decoding error'}."
                        ),
                        file_path=img.relative_path,
                        split=img.split,
                        evidence={
                            "file_size_bytes": img.file_size_bytes,
                            "extension": img.extension,
                            "reason": img.corruption_reason,
                        },
                        why_flagged="Full image bitstream decoding failed or pixel dimensions were invalid/blocked.",
                        possible_consequences=(
                            "Training epochs may crash mid-run or silently drop samples depending on dataloader error handling."
                        ),
                        recommended_next_step="Re-export, re-download, or remove the corrupted image and corresponding annotation.",
                    )
                )
            elif img.file_size_bytes > max_bytes:
                oversized_count += 1
                findings.append(
                    DetectorFinding(
                        issue_id=next_id(),
                        detector_name=self.name,
                        detector_version=self.version,
                        category=self.category,
                        severity=Severity.HIGH,
                        certainty=Certainty.DETERMINISTIC,
                        title="Oversized image file exceeds configured limit",
                        description=(
                            f"Image '{img.relative_path}' is {img.file_size_bytes / (1024 * 1024):.2f} MB, "
                            f"exceeding the {context.config.max_file_size_mb} MB limit."
                        ),
                        file_path=img.relative_path,
                        split=img.split,
                        evidence={
                            "file_size_bytes": img.file_size_bytes,
                            "limit_bytes": max_bytes,
                            "width": img.width,
                            "height": img.height,
                        },
                        why_flagged="File byte size exceeds configured max_file_size_mb threshold.",
                        possible_consequences=(
                            "Oversized images inflate RAM usage, slow down CPU preprocessing, and can cause OOM errors."
                        ),
                        recommended_next_step=(
                            "Verify whether the file is an uncompressed archival asset or resize/recompress a working copy."
                        ),
                    )
                )

        # 3. Skipped files (unsupported extensions, unsafe symlinks, unreadable paths)
        for skipped in context.skipped_files:
            context.cancellation_token.raise_if_cancelled()
            is_security = "symlink" in skipped.reason.lower() or "unsafe" in skipped.reason.lower()
            findings.append(
                DetectorFinding(
                    issue_id=next_id(),
                    detector_name=self.name,
                    detector_version=self.version,
                    category=self.category,
                    severity=Severity.MEDIUM if is_security else Severity.LOW,
                    certainty=Certainty.DETERMINISTIC,
                    title=(
                        "Unsafe or unreadable file skipped"
                        if is_security
                        else "Unsupported file type encountered in dataset"
                    ),
                    description=f"File '{skipped.relative_path}' was skipped: {skipped.reason}",
                    file_path=skipped.relative_path,
                    evidence={
                        "file_size_bytes": skipped.file_size_bytes,
                        "reason": skipped.reason,
                    },
                    why_flagged=skipped.reason,
                    possible_consequences=(
                        "Unexpected file types or broken symlinks can break dataset loaders or hide missing training assets."
                    ),
                    recommended_next_step=(
                        "Remove non-dataset artifacts or convert supported image formats to JPG/PNG/WEBP."
                    ),
                )
            )

        # 4. Missing images referenced by annotations (COCO)
        for missing_ref in context.parsed_dataset.missing_referenced_images:
            context.cancellation_token.raise_if_cancelled()
            findings.append(
                DetectorFinding(
                    issue_id=next_id(),
                    detector_name=self.name,
                    detector_version=self.version,
                    category=self.category,
                    severity=Severity.CRITICAL,
                    certainty=Certainty.DETERMINISTIC,
                    title="Annotation references missing image file",
                    description=(
                        f"Annotation file '{missing_ref['file']}' references image "
                        f"'{missing_ref['file_name']}' (image_id={missing_ref['image_id']}), "
                        "which was not found on disk."
                    ),
                    file_path=missing_ref["file"],
                    split=missing_ref.get("split"),
                    evidence=missing_ref,
                    why_flagged="Image entry in annotation metadata has no matching image file inside dataset root.",
                    possible_consequences="Training or evaluation pipelines reading COCO JSON will fail with FileNotFoundError.",
                    recommended_next_step="Restore the missing image file or remove its stale image/annotation records.",
                )
            )

        # 5. Missing annotation files for labelled datasets
        if context.parsed_dataset.dataset_format != DatasetFormat.UNLABELLED:
            split_by_rel = {img.relative_path: img.split for img in context.images}
            for img_rel in context.parsed_dataset.images_without_labels:
                context.cancellation_token.raise_if_cancelled()
                findings.append(
                    DetectorFinding(
                        issue_id=next_id(),
                        detector_name=self.name,
                        detector_version=self.version,
                        category=self.category,
                        severity=Severity.HIGH,
                        certainty=Certainty.DETERMINISTIC,
                        title="Image missing matching annotation/label",
                        description=(
                            f"Image '{img_rel}' has no matching annotation in "
                            f"{context.parsed_dataset.dataset_format.value.upper()} format."
                        ),
                        file_path=img_rel,
                        split=split_by_rel.get(img_rel, "unspecified"),
                        evidence={
                            "format": context.parsed_dataset.dataset_format.value,
                            "image_path": img_rel,
                        },
                        why_flagged=(
                            "No corresponding label file (YOLO) or annotated image reference (COCO) exists."
                        ),
                        possible_consequences=(
                            "Training loaders may skip the image or treat it unintentionally as a negative background sample."
                        ),
                        recommended_next_step=(
                            "Add the missing label file (or intentionally empty .txt if background-only in YOLO) or remove the unlabelled image."
                        ),
                    )
                )

        return DetectorResult(
            findings=findings,
            summary={
                "zero_byte_images": zero_byte_count,
                "corrupted_images": corrupted_count,
                "oversized_images": oversized_count,
                "skipped_files": len(context.skipped_files),
                "missing_referenced_images": len(context.parsed_dataset.missing_referenced_images),
                "images_without_labels": (
                    len(context.parsed_dataset.images_without_labels)
                    if context.parsed_dataset.dataset_format != DatasetFormat.UNLABELLED
                    else 0
                ),
            },
        )
