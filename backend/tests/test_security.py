"""Security & privacy tests: traversal, UNC, host/origin/auth guards, CSV escaping, read-only guarantee."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from datagate.api import create_app
from datagate.config import AppConfig
from datagate.core.enums import DatasetFormat
from datagate.core.exceptions import InvalidDatasetPathError, SecurityValidationError
from datagate.core.types import ScanConfigData
from datagate.reports.csv_report import _csv_safe
from datagate.scanners import run_scan_pipeline
from datagate.security import (
    check_symlink_within_root,
    safe_resolve_within,
    sanitize_log_value,
    validate_dataset_root,
)
from tests.conftest import snapshot_tree_hashes


def test_path_validation_rejects_traversal_and_unsafe_roots(tmp_path: Path):
    with pytest.raises(InvalidDatasetPathError):
        validate_dataset_root("")

    with pytest.raises(SecurityValidationError):
        validate_dataset_root("C:\\datasets\x00evil")

    with pytest.raises(SecurityValidationError):
        validate_dataset_root("\\\\server\\share\\dataset")

    with pytest.raises(InvalidDatasetPathError):
        validate_dataset_root(str(tmp_path / "does_not_exist"))

    drive_root = Path(tmp_path.anchor)
    with pytest.raises(SecurityValidationError):
        validate_dataset_root(str(drive_root))

    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    root = tmp_path / "ds"
    root.mkdir()
    with pytest.raises(SecurityValidationError):
        safe_resolve_within(root, "../outside.txt")


def test_symlink_escape_rejected_if_symlinks_supported(tmp_path: Path):
    root = tmp_path / "ds"
    root.mkdir()
    secret = tmp_path / "secret.jpg"
    secret.write_bytes(b"secret")
    link = root / "escape.jpg"
    try:
        link.symlink_to(secret)
    except OSError:
        pytest.skip("OS user lacks privilege to create symlinks in this test environment.")
    err = check_symlink_within_root(link, root)
    assert err is not None
    assert "outside" in err.lower()


def test_symlink_escape_guard_simulated(tmp_path: Path, monkeypatch):
    root = tmp_path / "ds"
    root.mkdir()
    child = root / "escape.jpg"
    child.write_bytes(b"placeholder")
    outside_target = tmp_path / "outside_secret.jpg"
    outside_target.write_bytes(b"secret")

    orig_is_symlink = Path.is_symlink
    orig_resolve = Path.resolve

    def fake_is_symlink(self: Path) -> bool:
        if self == child:
            return True
        return orig_is_symlink(self)

    def fake_resolve(self: Path, strict: bool = False) -> Path:
        if self == child:
            return outside_target
        return orig_resolve(self, strict=strict)

    monkeypatch.setattr(Path, "is_symlink", fake_is_symlink)
    monkeypatch.setattr(Path, "resolve", fake_resolve)

    err = check_symlink_within_root(child, root)
    assert err is not None
    assert "outside" in err.lower()


def test_oversized_decompression_bomb_and_script_safety(tmp_path: Path):
    from PIL import Image

    root = tmp_path / "safety_ds"
    root.mkdir()
    # Oversized file beyond 1 MB test threshold
    big_file = root / "huge.jpg"
    img = Image.new("RGB", (64, 64), (10, 20, 30))
    img.save(big_file, format="JPEG")
    # Pad bytes so file size exceeds 1 MB
    with big_file.open("ab") as f:
        f.write(b"\x00" * (1_200_000))

    # Malicious script sitting inside dataset directory must never execute and must be recorded skipped
    marker = tmp_path / "pwned.txt"
    evil_script = root / "exploit.py"
    evil_script.write_text(f"open({str(marker)!r}, 'w').write('owned')", encoding="utf-8")

    cfg = ScanConfigData(
        dataset_path=str(root),
        scan_name="safety-scan",
        dataset_format=DatasetFormat.UNLABELLED,
        max_file_size_mb=1,
    )
    res = run_scan_pipeline(scan_id="safety-1", config=cfg)
    assert not marker.exists()
    assert any("Oversized image file" in f.title for f in res.findings)
    assert any(sf.relative_path == "exploit.py" for sf in res.skipped_files)


def test_api_local_security_guards(tmp_path: Path):
    cfg = AppConfig(local_auth_enabled=True, db_path=str(tmp_path / "sec.db"))
    app = create_app(config=cfg, db_path=tmp_path / "sec.db")
    client = TestClient(app)

    # Reject DNS rebinding / non-localhost Host
    res_host = client.get("/api/health", headers={"Host": "evil.attacker.com"})
    assert res_host.status_code == 403

    # Reject unauthorized cross-origin
    res_origin = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert res_origin.status_code == 403

    # Reject state-changing request without CSRF/token header
    res_unauth = client.post("/api/datasets/inspect-path", json={"path": str(tmp_path)})
    assert res_unauth.status_code == 401

    # Succeed with local session token
    tok_res = client.get("/api/auth/session")
    assert tok_res.status_code == 200
    token = tok_res.json()["session_token"]

    auth_res = client.post(
        "/api/datasets/inspect-path",
        json={"path": str(tmp_path)},
        headers={"X-DataGate-Token": token},
    )
    assert auth_res.status_code == 200


def test_csv_formula_and_log_sanitization():
    assert _csv_safe("=cmd|'/C calc'!A0") == "'=cmd|'/C calc'!A0"
    assert _csv_safe("+1+1") == "'+1+1"
    assert _csv_safe("-2+3") == "'-2+3"
    assert _csv_safe("@SUM(A1:A2)") == "'@SUM(A1:A2)"
    assert _csv_safe("normal_path.jpg") == "normal_path.jpg"

    cleaned = sanitize_log_value("line1\r\nFAKE_LOG_ENTRY\x00")
    assert "\n" not in cleaned and "\r" not in cleaned and "\x00" not in cleaned


def test_scan_is_strictly_read_only(yolo_test_dataset: Path):
    before = snapshot_tree_hashes(yolo_test_dataset)
    cfg = ScanConfigData(
        dataset_path=str(yolo_test_dataset),
        scan_name="readonly-check",
        dataset_format=DatasetFormat.YOLO,
    )
    res = run_scan_pipeline(scan_id="ro-scan", config=cfg)
    after = snapshot_tree_hashes(yolo_test_dataset)
    assert before == after
    assert res.was_cancelled is False
