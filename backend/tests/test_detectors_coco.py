"""Tests for COCO JSON parsing, invalid JSON safety, and unlabelled dataset mode."""

from pathlib import Path

from datagate.core.enums import DatasetFormat, Severity
from datagate.core.types import ScanConfigData
from datagate.scanners import run_scan_pipeline


def test_coco_pipeline_detects_structural_and_bbox_defects(coco_test_dataset: Path):
    cfg = ScanConfigData(
        dataset_path=str(coco_test_dataset),
        scan_name="coco-qa",
        dataset_format=DatasetFormat.COCO,
        workers=2,
    )
    res = run_scan_pipeline(scan_id="test-coco-1", config=cfg)

    titles = [f.title for f in res.findings]
    assert any("Annotation references missing image file" in t for t in titles)
    assert any("COCO metadata dimensions mismatch" in t for t in titles)
    assert any("COCO bounding box extends outside image bounds" in t for t in titles)
    assert any("Zero-area or negative-dimension COCO" in t for t in titles)
    assert any("Duplicate or conflicting reference" in t for t in titles)
    assert any("Malformed annotation structure (dangling_image_ref)" in t for t in titles)
    assert any("Image missing matching annotation" in t for t in titles)


def test_coco_handles_malformed_json_safely(tmp_path: Path):
    root = tmp_path / "bad_coco"
    (root / "images").mkdir(parents=True)
    (root / "annotations").mkdir(parents=True)
    (root / "annotations" / "broken.json").write_text("{bad json", encoding="utf-8")

    cfg = ScanConfigData(
        dataset_path=str(root),
        scan_name="bad-json",
        dataset_format=DatasetFormat.COCO,
    )
    res = run_scan_pipeline(scan_id="test-coco-broken", config=cfg)
    assert any(
        f.severity == Severity.CRITICAL and "invalid_json" in f.title for f in res.findings
    )


def test_unlabelled_dataset_skips_annotation_checks(tmp_path: Path):
    from tests.conftest import make_sharp_image

    root = tmp_path / "raw_imgs"
    root.mkdir()
    make_sharp_image(root / "img1.png", fmt="PNG", seed=1)
    make_sharp_image(root / "img2.png", fmt="PNG", seed=2)

    cfg = ScanConfigData(
        dataset_path=str(root),
        scan_name="unlabelled-clean",
        dataset_format=DatasetFormat.UNLABELLED,
    )
    res = run_scan_pipeline(scan_id="test-unlabelled", config=cfg)
    assert len(res.images) == 2
    assert len(res.findings) == 0
