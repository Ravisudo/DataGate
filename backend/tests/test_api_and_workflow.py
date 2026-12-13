"""End-to-end FastAPI backend tests: scans, progress, cancellation, previews, comparisons, reports, settings."""

import json
import shutil
import time
from pathlib import Path

from fastapi.testclient import TestClient

from datagate.api import create_app
from datagate.config import AppConfig
from tests.conftest import make_sharp_image


def _auth_headers(client: TestClient) -> dict:
    tok = client.get("/api/auth/session").json()["session_token"]
    return {"X-DataGate-Request": "pytest", "X-DataGate-Token": tok}


def _wait_for_scan_done(client: TestClient, scan_id: str, timeout_sec: float = 15.0) -> dict:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        prog = client.get(f"/api/scans/{scan_id}/progress").json()
        if prog["status"] in {"completed", "cancelled", "failed"}:
            return prog
        time.sleep(0.1)
    raise AssertionError(f"Scan {scan_id} did not finish within {timeout_sec}s")


def test_full_api_workflow_scan_compare_report_and_settings(tmp_path: Path, yolo_test_dataset: Path):
    db_path = tmp_path / "api_test.db"
    reports_dir = tmp_path / "reports"
    cfg = AppConfig(
        db_path=str(db_path),
        reports_dir=str(reports_dir),
        local_auth_enabled=True,
    )
    app = create_app(config=cfg, db_path=db_path)
    client = TestClient(app)
    headers = _auth_headers(client)

    # 1. Health & initial empty dashboard
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["telemetry_enabled"] is False

    dash_empty = client.get("/api/dashboard").json()
    assert dash_empty["total_scans"] == 0

    # 2. Settings persistence
    cur_settings = client.get("/api/settings").json()
    cur_settings["reports_dir"] = str(reports_dir)
    cur_settings["default_workers"] = 2
    cur_settings["theme"] = "dark"
    upd = client.put("/api/settings", json=cur_settings, headers=headers)
    assert upd.status_code == 200
    assert upd.json()["theme"] == "dark"
    assert upd.json()["default_workers"] == 2

    # 3. Inspect path
    insp = client.post(
        "/api/datasets/inspect-path",
        json={"path": str(yolo_test_dataset)},
        headers=headers,
    )
    assert insp.status_code == 200
    assert insp.json()["suggested_format"] == "yolo"
    assert set(["train", "val", "test"]).issubset(set(insp.json()["detected_splits"]))

    # 4. Run scan v1
    create_v1 = client.post(
        "/api/scans",
        json={
            "dataset_path": str(yolo_test_dataset),
            "scan_name": "YOLO QA v1",
            "dataset_format": "yolo",
            "workers": 2,
        },
        headers=headers,
    )
    assert create_v1.status_code == 201
    scan_v1_id = create_v1.json()["id"]
    prog_v1 = _wait_for_scan_done(client, scan_v1_id)
    assert prog_v1["status"] == "completed"

    # 5. Query findings, filters, duplicates, distribution, images, safe preview
    detail_v1 = client.get(f"/api/scans/{scan_v1_id}").json()
    assert detail_v1["total_issues"] > 0
    assert "box_size_buckets" in detail_v1["summary"]

    crit_findings = client.get(
        f"/api/scans/{scan_v1_id}/findings?severity=CRITICAL"
    ).json()
    assert crit_findings["total"] >= 3

    dups = client.get(f"/api/scans/{scan_v1_id}/duplicates").json()
    assert len(dups) >= 2

    dist = client.get(f"/api/scans/{scan_v1_id}/distribution").json()
    assert len(dist["totals_by_class"]) >= 2

    imgs = client.get(f"/api/scans/{scan_v1_id}/images?sort_by=blur_asc").json()
    assert imgs["total"] >= 15
    assert "blur_buckets" in imgs["quality_summary"]
    car_img = next(i for i in imgs["items"] if i["relative_path"] == "train/images/car_01.jpg")
    assert len(car_img["boxes"]) == 1
    assert car_img["boxes"][0]["class_name"] == "car"
    assert car_img["boxes"][0]["valid"] is True

    # Preview valid image inside dataset
    prev_ok = client.get(
        f"/api/scans/{scan_v1_id}/preview",
        params={"path": "train/images/car_01.jpg"},
    )
    assert prev_ok.status_code == 200
    assert prev_ok.headers["content-type"] == "image/jpeg"

    # Preview traversal / unregistered path blocked
    prev_bad = client.get(
        f"/api/scans/{scan_v1_id}/preview",
        params={"path": "../../etc/passwd"},
    )
    assert prev_bad.status_code == 400

    # 6. Export HTML, JSON, CSV reports and verify downloads
    for fmt in ("html", "json", "csv"):
        rep_res = client.post(
            "/api/reports",
            json={"scan_id": scan_v1_id, "format": fmt},
            headers=headers,
        )
        assert rep_res.status_code == 201
        rep_id = rep_res.json()["id"]
        dl = client.get(f"/api/reports/{rep_id}?download=1")
        assert dl.status_code == 200
        if fmt == "json":
            parsed_json = json.loads(dl.text)
            assert parsed_json["scan"]["id"] == scan_v1_id
            assert len(parsed_json["limitations"]) >= 1
        elif fmt == "html":
            assert "DataGate AI Dataset Audit Report" in dl.text
        elif fmt == "csv":
            assert "issue_id,severity,certainty" in dl.text

    # 7. Mutate a copy of dataset to create v2 (fix corrupt image, add image, modify image) and compare!
    v2_dir = tmp_path / "yolo_qa_v2"
    shutil.copytree(yolo_test_dataset, v2_dir)
    # Fix corrupt & zero images + add a new image
    make_sharp_image(v2_dir / "train" / "images" / "corrupt.jpg", seed=500)
    (v2_dir / "train" / "images" / "zero.jpg").unlink()
    (v2_dir / "train" / "labels" / "zero.txt").unlink()
    make_sharp_image(v2_dir / "train" / "images" / "new_sign.jpg", seed=501)
    (v2_dir / "train" / "labels" / "new_sign.txt").write_text("2 0.5 0.5 0.2 0.2\n", encoding="utf-8")

    create_v2 = client.post(
        "/api/scans",
        json={
            "dataset_path": str(v2_dir),
            "scan_name": "YOLO QA v2",
            "dataset_format": "yolo",
            "workers": 2,
        },
        headers=headers,
    )
    assert create_v2.status_code == 201
    scan_v2_id = create_v2.json()["id"]
    prog_v2 = _wait_for_scan_done(client, scan_v2_id)
    assert prog_v2["status"] == "completed"

    comp_res = client.post(
        "/api/comparisons",
        json={"base_scan_id": scan_v1_id, "target_scan_id": scan_v2_id},
        headers=headers,
    )
    assert comp_res.status_code == 201
    comp = comp_res.json()["summary"]
    assert "train/images/new_sign.jpg" in comp["added_images"]
    assert "train/images/zero.jpg" in comp["removed_images"]
    assert any(ch["relative_path"] == "train/images/corrupt.jpg" for ch in comp["changed_hashes"])
    assert comp["resolved_issues_count"] >= 2

    # 8. Dashboard & moved dataset check
    dash_pop = client.get("/api/dashboard").json()
    assert dash_pop["total_datasets"] == 2
    assert dash_pop["completed_scans"] == 2

    shutil.rmtree(v2_dir)
    ds_list = client.get("/api/datasets").json()
    v2_ds = next(d for d in ds_list if d["name"] == "yolo_qa_v2")
    assert v2_ds["exists_on_disk"] is False


def test_scan_cancellation_leaves_db_consistent(tmp_path: Path):
    # Create 80 images so scan runs long enough to cancel deterministically
    ds = tmp_path / "cancel_ds"
    ds.mkdir()
    for i in range(80):
        make_sharp_image(ds / f"img_{i:03d}.png", width=256, height=256, seed=i, fmt="PNG")

    db_path = tmp_path / "cancel.db"
    cfg = AppConfig(db_path=str(db_path), local_auth_enabled=True)
    app = create_app(config=cfg, db_path=db_path)
    client = TestClient(app)
    headers = _auth_headers(client)

    res = client.post(
        "/api/scans",
        json={
            "dataset_path": str(ds),
            "scan_name": "Cancellable Scan",
            "dataset_format": "unlabelled",
            "workers": 1,
        },
        headers=headers,
    )
    assert res.status_code == 201
    scan_id = res.json()["id"]

    cancel_res = client.post(f"/api/scans/{scan_id}/cancel", headers=headers)
    assert cancel_res.status_code == 200
    prog = _wait_for_scan_done(client, scan_id)
    assert prog["status"] == "cancelled"
    detail = client.get(f"/api/scans/{scan_id}").json()
    assert detail["status"] == "cancelled"
