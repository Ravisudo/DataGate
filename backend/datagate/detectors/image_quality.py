"""Detector 4: Image quality metrics & heuristic anomaly checks (resolution, blur, aspect ratio, color)."""

from datagate.core.enums import Certainty, IssueCategory, Severity
from datagate.core.types import DetectorFinding
from datagate.detectors.base import BaseDetector, DetectorContext, DetectorResult


class ImageQualityDetector(BaseDetector):
    name = "image_quality"
    version = "1.0.0"
    category = IssueCategory.IMAGE_QUALITY
    description = (
        "Measures dimensions, aspect ratios, grayscale status, brightness statistics, "
        "and Laplacian variance blur heuristics."
    )

    def run(self, context: DetectorContext) -> DetectorResult:
        findings: list[DetectorFinding] = []
        counter = 0

        def next_id() -> str:
            nonlocal counter
            counter += 1
            return f"QUAL-{counter:04d}"

        valid_images = [img for img in context.images if img.is_valid and img.width and img.height]
        grayscale_count = sum(1 for img in valid_images if img.is_grayscale)
        rgb_count = len(valid_images) - grayscale_count
        dataset_mostly_color = rgb_count > grayscale_count and rgb_count > 0

        low_res_count = 0
        extreme_ar_count = 0
        blur_count = 0
        exposure_count = 0

        for img in valid_images:
            context.cancellation_token.raise_if_cancelled()
            w = img.width or 0
            h = img.height or 0

            # 1. Low resolution check
            if w < context.config.min_width or h < context.config.min_height:
                low_res_count += 1
                findings.append(
                    DetectorFinding(
                        issue_id=next_id(),
                        detector_name=self.name,
                        detector_version=self.version,
                        category=self.category,
                        severity=Severity.MEDIUM,
                        certainty=Certainty.DETERMINISTIC,
                        title="Low-resolution image below configured minimum",
                        description=(
                            f"Image '{img.relative_path}' measures {w}x{h} px, below minimum "
                            f"{context.config.min_width}x{context.config.min_height} px."
                        ),
                        file_path=img.relative_path,
                        split=img.split,
                        evidence={
                            "width": w,
                            "height": h,
                            "min_width": context.config.min_width,
                            "min_height": context.config.min_height,
                        },
                        why_flagged="Image width or height is smaller than configured minimum dimensions.",
                        possible_consequences=(
                            "Upscaling tiny images during training degrades object edges and small-object detection."
                        ),
                        recommended_next_step=(
                            "Review whether tiny resolution is intentional for your model input size or replace/exclude."
                        ),
                    )
                )

            # 2. Extreme aspect ratio check
            ar_max = max(w / h, h / w)
            if ar_max > context.config.max_aspect_ratio:
                extreme_ar_count += 1
                findings.append(
                    DetectorFinding(
                        issue_id=next_id(),
                        detector_name=self.name,
                        detector_version=self.version,
                        category=self.category,
                        severity=Severity.LOW,
                        certainty=Certainty.DETERMINISTIC,
                        title="Extreme aspect ratio detected",
                        description=(
                            f"Image '{img.relative_path}' ({w}x{h}) has aspect ratio {ar_max:.2f}:1, "
                            f"exceeding {context.config.max_aspect_ratio:.1f}:1."
                        ),
                        file_path=img.relative_path,
                        split=img.split,
                        evidence={
                            "width": w,
                            "height": h,
                            "aspect_ratio_max": round(ar_max, 2),
                            "threshold": context.config.max_aspect_ratio,
                        },
                        why_flagged="Ratio between longer and shorter side exceeds configured max_aspect_ratio.",
                        possible_consequences=(
                            "Square letterbox/stretch resizing heavily distorts or shrinks content on extreme aspect ratios."
                        ),
                        recommended_next_step=(
                            "Inspect whether this is a panoramic/cropped strip artifact and verify resize/tiling preprocessing."
                        ),
                    )
                )

            # 3. Blur heuristic via Laplacian variance
            if img.blur_score is not None and img.blur_score < context.config.blur_laplacian_threshold:
                blur_count += 1
                findings.append(
                    DetectorFinding(
                        issue_id=next_id(),
                        detector_name=self.name,
                        detector_version=self.version,
                        category=self.category,
                        severity=Severity.MEDIUM,
                        certainty=Certainty.HEURISTIC,
                        title="Possible blurry or low-detail image (heuristic)",
                        description=(
                            f"Image '{img.relative_path}' scored Laplacian variance {img.blur_score:.2f} "
                            f"(threshold < {context.config.blur_laplacian_threshold:.1f})."
                        ),
                        file_path=img.relative_path,
                        split=img.split,
                        evidence={
                            "blur_laplacian_variance": img.blur_score,
                            "threshold": context.config.blur_laplacian_threshold,
                            "width": w,
                            "height": h,
                        },
                        why_flagged=(
                            "Edge high-frequency energy (variance of Laplacian) falls below configured heuristic threshold."
                        ),
                        possible_consequences=(
                            "Motion blur or defocus can obscure object boundaries; however, clean smooth skies, "
                            "close-ups, or minimalist backgrounds also score low without being defective."
                        ),
                        recommended_next_step=(
                            "Inspect image preview manually before removing—Laplacian variance is a heuristic indicator, not a definitive blur label."
                        ),
                    )
                )

            # 4. Unusual brightness / flat contrast heuristic
            if img.mean_r is not None and img.mean_g is not None and img.mean_b is not None and img.std_brightness is not None:
                mean_luma = (img.mean_r + img.mean_g + img.mean_b) / 3.0
                if img.std_brightness < 8.0 or mean_luma < 12.0 or mean_luma > 245.0:
                    exposure_count += 1
                    reason = (
                        "near-uniform/blank pixel variance"
                        if img.std_brightness < 8.0
                        else ("extremely dark exposure" if mean_luma < 12.0 else "heavily overexposed/white frame")
                    )
                    findings.append(
                        DetectorFinding(
                            issue_id=next_id(),
                            detector_name=self.name,
                            detector_version=self.version,
                            category=self.category,
                            severity=Severity.LOW,
                            certainty=Certainty.HEURISTIC,
                            title=f"Unusual brightness/contrast distribution ({reason})",
                            description=(
                                f"Image '{img.relative_path}' shows {reason} "
                                f"(mean brightness={mean_luma:.1f}, std={img.std_brightness:.2f})."
                            ),
                            file_path=img.relative_path,
                            split=img.split,
                            evidence={
                                "mean_rgb": [img.mean_r, img.mean_g, img.mean_b],
                                "mean_brightness": round(mean_luma, 2),
                                "std_brightness": img.std_brightness,
                            },
                            why_flagged=f"Image statistics triggered {reason} heuristic check.",
                            possible_consequences=(
                                "Blank, lens-cap, or washed-out frames may add uninformative noise unless intentionally sampled."
                            ),
                            recommended_next_step="Verify image preview to confirm valid capture conditions.",
                        )
                    )

            # 5. Grayscale image inside predominantly RGB dataset
            if img.is_grayscale and dataset_mostly_color:
                findings.append(
                    DetectorFinding(
                        issue_id=next_id(),
                        detector_name=self.name,
                        detector_version=self.version,
                        category=self.category,
                        severity=Severity.LOW,
                        certainty=Certainty.HEURISTIC,
                        title="Grayscale image in predominantly color dataset",
                        description=(
                            f"Image '{img.relative_path}' is grayscale (mode={img.color_mode}) while "
                            f"{rgb_count}/{len(valid_images)} images contain RGB color variation."
                        ),
                        file_path=img.relative_path,
                        split=img.split,
                        evidence={
                            "color_mode": img.color_mode,
                            "grayscale_count": grayscale_count,
                            "rgb_count": rgb_count,
                        },
                        why_flagged="Image has negligible chroma difference across R/G/B channels.",
                        possible_consequences=(
                            "Color normalization pipelines or models sensitive to chroma cues may behave inconsistently."
                        ),
                        recommended_next_step="Confirm whether monochrome imagery is expected in this dataset.",
                    )
                )

        return DetectorResult(
            findings=findings,
            summary={
                "valid_images_analyzed": len(valid_images),
                "low_resolution_count": low_res_count,
                "extreme_aspect_ratio_count": extreme_ar_count,
                "possible_blur_count": blur_count,
                "unusual_exposure_count": exposure_count,
                "grayscale_count": grayscale_count,
            },
        )
