"""Tests for the DataGate Typer CLI sharing the exact scanning engine."""

from pathlib import Path

from typer.testing import CliRunner

from datagate.config import get_app_config
from datagate_cli.main import app

runner = CliRunner()


def test_cli_version_and_doctor():
    v_res = runner.invoke(app, ["version"])
    assert v_res.exit_code == 0
    assert "DataGate" in v_res.stdout

    d_res = runner.invoke(app, ["doctor"])
    assert d_res.exit_code == 0
    assert "DataGate System Diagnostics" in d_res.stdout


def test_cli_scan_report_compare_and_error_exit_codes(
    tmp_path: Path,
    monkeypatch,
    yolo_test_dataset: Path,
    coco_test_dataset: Path,
):
    monkeypatch.setenv("DATAGATE_DB_PATH", str(tmp_path / "cli_test.db"))
    monkeypatch.setenv("DATAGATE_REPORTS_DIR", str(tmp_path / "cli_reports"))
    get_app_config.cache_clear()

    # Invalid path exits 1
    bad_res = runner.invoke(app, ["scan", str(tmp_path / "missing_dir"), "--format", "yolo"])
    assert bad_res.exit_code == 1

    # YOLO scan with --fail-on-critical exits 2 because fixture has CRITICAL defects
    crit_res = runner.invoke(
        app,
        [
            "scan",
            str(yolo_test_dataset),
            "--format",
            "yolo",
            "--output",
            str(tmp_path / "out_reports"),
            "--report-format",
            "all",
            "--fail-on-critical",
        ],
    )
    assert crit_res.exit_code == 2
    assert "CRITICAL finding(s)" in crit_res.stdout
    assert len(list((tmp_path / "out_reports").glob("*.html"))) == 1
    assert len(list((tmp_path / "out_reports").glob("*.json"))) == 1
    assert len(list((tmp_path / "out_reports").glob("*.csv"))) == 1

    # COCO scan succeeds with code 0 when --fail-on-critical is omitted
    coco_res = runner.invoke(app, ["scan", str(coco_test_dataset), "--format", "coco"])
    assert coco_res.exit_code == 0
    assert "Scan Completed" in coco_res.stdout

    # List scans
    list_res = runner.invoke(app, ["scans"])
    assert list_res.exit_code == 0
    assert "Recent DataGate Scans" in list_res.stdout

    get_app_config.cache_clear()
