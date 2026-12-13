"""Tests for YOLO parsing and all core quality, duplicate, annotation, distribution, and leakage detectors."""

from pathlib import Path

from datagate.core.enums import Certainty, DatasetFormat, Severity
from datagate.core.types import ScanConfigData
from datagate.scanners import run_scan_pipeline


def test_yolo_pipeline_detects_all_known_defects(yolo_test_dataset: Path):
    cfg = ScanConfigData(
        dataset_path=str(yolo_test_dataset),
        scan_name="yolo-full-qa",
        dataset_format=DatasetFormat.YOLO,
        workers=2,
        phash_max_distance=8,
        blur_laplacian_threshold=100.0,
        min_width=64,
        min_height=64,
        max_aspect_ratio=6.0,
        imbalance_ratio_threshold=10.0,
    )
    res = run_scan_pipeline(scan_id="test-yolo-1", config=cfg)

    titles = [f.title for f in res.findings]
    detectors = {f.detector_name for f in res.findings}

    # Verify all key detectors produced findings
    assert "file_integrity" in detectors
    assert "exact_duplicates" in detectors
    assert "near_duplicates" in detectors
    assert "image_quality" in detectors
    assert "annotation_validation" in detectors
    assert "annotation_anomaly" in detectors
    assert "class_distribution" in detectors
    assert "dataset_leakage" in detectors

    # Integrity checks
    assert any("Zero-byte" in t for t in titles)
    assert any("Corrupted" in t for t in titles)
    assert any("Unsupported file type" in t for t in titles)
    assert any("Image missing matching annotation" in t for t in titles)
    assert len(res.skipped_files) >= 1

    # Duplicates & cross-split leakage
    exact_groups = [g for g in res.duplicate_groups if g.group_type == "exact"]
    near_groups = [g for g in res.duplicate_groups if g.group_type == "near"]
    assert len(exact_groups) == 1
    assert exact_groups[0].is_cross_split is True
    assert exact_groups[0].member_count == 3
    assert len(near_groups) >= 1
    assert any(
        f.detector_name == "dataset_leakage" and f.severity == Severity.CRITICAL
        for f in res.findings
    )

    # Quality heuristics
    assert any("Possible blurry" in t for t in titles)
    assert any("Low-resolution" in t for t in titles)
    assert any("Extreme aspect ratio" in t for t in titles)
    blur_finding = next(f for f in res.findings if "Possible blurry" in f.title)
    assert blur_finding.certainty == Certainty.HEURISTIC

    # Annotation validation & anomalies
    assert any("Out-of-range YOLO normalized coordinates" in t for t in titles)
    assert any("Zero-area or negative-dimension YOLO" in t for t in titles)
    assert any("Unmapped class ID" in t for t in titles)
    assert any("Invalid annotation record syntax" in t for t in titles)
    assert any("Empty annotation label file" in t for t in titles)
    assert any("Orphan label file" in t for t in titles)
    assert any("Extremely small bounding box" in t for t in titles)

    # Class distribution imbalance & non-bias statement
    imbalance_findings = [f for f in res.findings if "imbalance" in f.title.lower()]
    assert len(imbalance_findings) == 1
    assert "do not establish bias" in imbalance_findings[0].description.lower()
