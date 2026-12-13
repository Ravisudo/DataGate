"""Core read-only scanning pipeline orchestrating discovery, inspection, parsing, and detectors."""

import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from datagate.config import get_app_config
from datagate.core.enums import SEVERITY_ORDER
from datagate.core.exceptions import ScanCancelledError
from datagate.core.progress import CancellationToken, ProgressCallback, ProgressTracker
from datagate.core.types import (
    ClassDistributionRow,
    DetectorFinding,
    DetectorRunRecord,
    DuplicateGroupData,
    ImageInspectionResult,
    ScanConfigData,
    ScanExecutionResult,
)
from datagate.detectors import DetectorContext, get_enabled_detectors
from datagate.parsers import get_parser
from datagate.scanners.discovery import discover_dataset_files
from datagate.scanners.image_inspector import inspect_image_file
from datagate.security.paths import validate_dataset_root

HashCacheKey = Tuple[str, int, int]  # (canonical_path, file_size_bytes, mtime_ns)
HashCacheValue = Tuple[str, Optional[str]]  # (sha256, phash)


def compute_dataset_quality_score(
    total_images: int,
    corrupted_images: int,
    findings: List[DetectorFinding],
) -> float:
    """Compute a transparent, bounded [0, 100] heuristic quality index from observed findings.

    Not a guarantee of model performance; reflects density and severity of detected issues.
    """
    if total_images == 0:
        return 0.0

    penalty = 0.0
    weights = {
        "CRITICAL": 12.0,
        "HIGH": 5.0,
        "MEDIUM": 2.0,
        "LOW": 0.5,
        "INFO": 0.0,
    }
    # Normalize penalties gently against dataset scale so large datasets aren't clamped to 0 by a few warnings
    scale = max(10.0, float(total_images) ** 0.65)
    for finding in findings:
        penalty += weights.get(finding.severity.value, 0.0)

    corrupt_penalty = (corrupted_images / max(1, total_images)) * 40.0
    normalized_penalty = (penalty / scale) * 8.0 + corrupt_penalty
    return round(max(0.0, min(100.0, 100.0 - normalized_penalty)), 1)


def run_scan_pipeline(
    scan_id: str,
    config: ScanConfigData,
    cancellation_token: Optional[CancellationToken] = None,
    progress_callback: Optional[ProgressCallback] = None,
    hash_cache: Optional[Dict[HashCacheKey, HashCacheValue]] = None,
) -> ScanExecutionResult:
    """Execute the full DataGate dataset scanning pipeline on a validated local directory.

    This function is strictly read-only on the dataset directory and shared identically by
    both the FastAPI backend service and the DataGate CLI.
    """
    app_cfg = get_app_config()
    token = cancellation_token or CancellationToken()
    tracker = ProgressTracker(scan_id=scan_id, callback=progress_callback)
    started = time.monotonic()

    dataset_root: Path = validate_dataset_root(config.dataset_path)
    tracker.set_stage("discovering_files", detector="discovery")

    discovered_files, skipped_files = discover_dataset_files(
        root=dataset_root,
        config=config,
        cancellation_token=token,
    )
    if skipped_files:
        tracker.increment_skipped(len(skipped_files))

    image_files = [f for f in discovered_files if f.is_supported_image]
    tracker.set_total_files(len(image_files))
    tracker.set_stage("inspecting_images", detector="image_inspector")

    max_file_bytes = max(1, config.max_file_size_mb) * 1024 * 1024
    max_pixels = app_cfg.max_image_pixels
    worker_count = max(1, min(16, config.workers))

    inspected_results: List[Optional[ImageInspectionResult]] = [None] * len(image_files)
    cache_lookup = hash_cache or {}

    if image_files:
        with ThreadPoolExecutor(max_workers=worker_count, thread_name_prefix="dg-img") as pool:
            pending_futures = {}
            next_idx = 0
            max_in_flight = worker_count * 4

            def submit_next() -> bool:
                nonlocal next_idx
                if next_idx >= len(image_files) or token.is_cancelled:
                    return False
                f = image_files[next_idx]
                cpath = str(f.absolute_path.resolve())
                cached = (
                    cache_lookup.get((cpath, f.file_size_bytes, f.mtime_ns))
                    if config.use_hash_cache
                    else None
                )
                fut = pool.submit(
                    inspect_image_file,
                    f,
                    max_file_bytes,
                    max_pixels,
                    cached,
                )
                pending_futures[fut] = next_idx
                next_idx += 1
                return True

            for _ in range(min(max_in_flight, len(image_files))):
                submit_next()

            while pending_futures:
                if token.is_cancelled:
                    for fut in pending_futures:
                        fut.cancel()
                    raise ScanCancelledError("Scan cancelled during image inspection.")

                done, _ = wait(pending_futures.keys(), timeout=0.25, return_when=FIRST_COMPLETED)
                for fut in done:
                    idx = pending_futures.pop(fut)
                    inspected_results[idx] = fut.result()
                    tracker.increment_processed(1)
                    submit_next()

    images: List[ImageInspectionResult] = [r for r in inspected_results if r is not None]

    token.raise_if_cancelled()
    tracker.set_stage("parsing_annotations", detector=f"parser:{config.dataset_format.value}")
    parser = get_parser(config.dataset_format)
    parsed_dataset = parser.parse(
        root=dataset_root,
        discovered_images=discovered_files,
        config=config,
        cancellation_token=token,
    )

    context = DetectorContext(
        scan_id=scan_id,
        config=config,
        discovered_files=discovered_files,
        images=images,
        skipped_files=skipped_files,
        parsed_dataset=parsed_dataset,
        cancellation_token=token,
        progress_tracker=tracker,
    )

    all_findings: List[DetectorFinding] = []
    all_dup_groups: List[DuplicateGroupData] = []
    all_class_dist: List[ClassDistributionRow] = []
    detector_runs: List[DetectorRunRecord] = []

    detectors = get_enabled_detectors(config.enabled_detectors)
    for detector in detectors:
        token.raise_if_cancelled()
        tracker.set_stage("running_detectors", detector=detector.name, force=True)
        det_start = time.monotonic()
        res = detector.run(context)
        det_ms = round((time.monotonic() - det_start) * 1000.0, 2)

        for finding in res.findings:
            tracker.record_issue(finding.severity, 1)

        all_findings.extend(res.findings)
        all_dup_groups.extend(res.duplicate_groups)
        all_class_dist.extend(res.class_distribution)
        detector_runs.append(
            DetectorRunRecord(
                detector_name=detector.name,
                detector_version=detector.version,
                status="completed",
                issues_count=len(res.findings),
                duration_ms=det_ms,
                summary=res.summary,
            )
        )

    # Sort findings deterministically by severity then issue_id
    all_findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 99), f.issue_id))

    duration = round(time.monotonic() - started, 3)
    tracker.set_stage("completed", detector="", force=True)

    return ScanExecutionResult(
        scan_id=scan_id,
        dataset_root=dataset_root,
        config=config,
        images=images,
        skipped_files=skipped_files,
        parsed_dataset=parsed_dataset,
        findings=all_findings,
        duplicate_groups=all_dup_groups,
        class_distribution=all_class_dist,
        detector_runs=detector_runs,
        duration_seconds=duration,
        was_cancelled=False,
    )
