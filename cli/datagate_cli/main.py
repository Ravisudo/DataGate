"""DataGate CLI powered by Typer, sharing the exact same scanning engine as the web UI."""

import logging
import platform
import sys
import webbrowser
from pathlib import Path
from typing import Optional

import typer
import uvicorn
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

from datagate import ENGINE_NAME, __version__
from datagate.api import create_app
from datagate.config import get_app_config
from datagate.core.enums import DatasetFormat
from datagate.core.exceptions import DataGateError
from datagate.core.progress import ProgressSnapshot
from datagate.schemas import CreateScanRequest
from datagate.security.paths import sanitize_log_value
from datagate.services import ComparisonService, ReportService, ScanService
from datagate.storage import DatabaseManager

app = typer.Typer(
    name="datagate",
    help="DataGate CLI — Find data problems before they become AI problems.",
    no_args_is_help=True,
)
console = Console()


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.WARNING
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


@app.command()
def version() -> None:
    """Show DataGate engine, CLI, and Python version information."""
    console.print(
        Panel.fit(
            f"[bold cyan]DataGate[/bold cyan] v{__version__}\n"
            f"Engine: {ENGINE_NAME}\n"
            f"Python: {platform.python_version()} ({platform.machine()})\n"
            f"OS: {platform.system()} {platform.release()}",
            title="DataGate Version",
        )
    )


@app.command()
def doctor() -> None:
    """Verify local dependencies, SQLite storage, report directory, and hardware readiness."""
    cfg = get_app_config()
    table = Table(title="DataGate System Diagnostics")
    table.add_column("Check", style="bold")
    table.add_column("Status")
    table.add_column("Details")

    all_ok = True

    def check_import(label: str, module_name: str) -> None:
        nonlocal all_ok
        try:
            mod = __import__(module_name)
            ver = getattr(mod, "__version__", "installed")
            table.add_row(label, "[green]OK[/green]", str(ver))
        except Exception as exc:
            all_ok = False
            table.add_row(label, "[red]FAIL[/red]", str(exc))

    table.add_row("Python", "[green]OK[/green]", platform.python_version())
    check_import("FastAPI", "fastapi")
    check_import("SQLAlchemy", "sqlalchemy")
    check_import("Pillow", "PIL")
    check_import("OpenCV", "cv2")
    check_import("NumPy", "numpy")
    check_import("PyYAML", "yaml")

    try:
        db = DatabaseManager(cfg.resolved_db_path)
        with db.session_scope():
            pass
        table.add_row("SQLite DB", "[green]OK[/green]", str(cfg.resolved_db_path))
    except Exception as exc:
        all_ok = False
        table.add_row("SQLite DB", "[red]FAIL[/red]", str(exc))

    try:
        cfg.resolved_reports_dir.mkdir(parents=True, exist_ok=True)
        table.add_row("Reports Dir", "[green]OK[/green]", str(cfg.resolved_reports_dir))
    except Exception as exc:
        all_ok = False
        table.add_row("Reports Dir", "[red]FAIL[/red]", str(exc))

    table.add_row(
        "Local Privacy Mode",
        "[green]OK[/green]",
        f"Bind={cfg.host}:{cfg.port}, Telemetry={'ON' if cfg.telemetry_enabled else 'OFF'}",
    )
    console.print(table)
    if not all_ok:
        raise typer.Exit(code=1)


@app.command()
def scan(
    dataset_path: str = typer.Argument(..., help="Local path to the dataset directory to scan."),
    format: DatasetFormat = typer.Option(
        DatasetFormat.YOLO,
        "--format",
        "-f",
        help="Dataset annotation format: yolo, coco, or unlabelled.",
    ),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Custom human-readable scan name."),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Directory where exported report(s) will be written."
    ),
    report_format: str = typer.Option(
        "html",
        "--report-format",
        "-r",
        help="Auto-generated report format when --output is given (html, json, csv, all, none).",
    ),
    workers: int = typer.Option(4, "--workers", "-w", min=1, max=16, help="Worker thread count."),
    phash_threshold: int = typer.Option(
        8, "--phash-threshold", min=0, max=32, help="Max pHash Hamming distance for near-duplicates."
    ),
    blur_threshold: float = typer.Option(
        100.0, "--blur-threshold", min=0.0, help="Laplacian variance threshold for possible blur."
    ),
    fail_on_critical: bool = typer.Option(
        False, "--fail-on-critical", help="Exit with code 2 if any CRITICAL findings are detected."
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable verbose debug logging."),
) -> None:
    """Scan a local image dataset in read-only mode using the DataGate engine."""
    _configure_logging(verbose)
    cfg = get_app_config()
    db = DatabaseManager(cfg.resolved_db_path)
    scan_service = ScanService(db)

    try:
        req = CreateScanRequest(
            dataset_path=dataset_path,
            scan_name=name,
            dataset_format=format,
            workers=workers,
            phash_max_distance=phash_threshold,
            blur_laplacian_threshold=blur_threshold,
        )
    except Exception as exc:
        console.print(f"[red]Invalid scan configuration:[/red] {exc}")
        raise typer.Exit(code=1)

    with Progress(
        SpinnerColumn(),
        TextColumn("[bold blue]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task_id = progress.add_task("Initializing scan...", total=100)

        def on_progress(snap: ProgressSnapshot) -> None:
            label = f"{snap.current_stage}"
            if snap.current_detector:
                label += f" ({snap.current_detector})"
            if snap.total_files > 0:
                progress.update(
                    task_id,
                    description=label,
                    total=snap.total_files,
                    completed=snap.files_processed,
                )
            else:
                progress.update(task_id, description=label)

        try:
            summary = scan_service.run_scan_sync(req, progress_callback=on_progress)
        except DataGateError as exc:
            console.print(f"[red]Scan failed:[/red] {exc}")
            raise typer.Exit(code=1)
        except Exception as exc:
            console.print(f"[red]Unexpected error during scan:[/red] {sanitize_log_value(exc)}")
            raise typer.Exit(code=1)

    result_table = Table(title=f"Scan Completed: {summary.name}")
    result_table.add_column("Metric", style="bold")
    result_table.add_column("Value")
    result_table.add_row("Scan ID", summary.id)
    result_table.add_row("Dataset Path", summary.root_path)
    result_table.add_row("Format", summary.format.upper())
    result_table.add_row("Images Inspected", f"{summary.total_images} ({summary.corrupted_images} corrupted)")
    result_table.add_row("Skipped Files", str(summary.skipped_files_count))
    result_table.add_row("Annotations", str(summary.total_annotations))
    result_table.add_row("Quality Index", str(summary.quality_score))
    result_table.add_row(
        "Findings",
        f"Total {summary.total_issues} (CRITICAL={summary.critical_count}, HIGH={summary.high_count}, "
        f"MEDIUM={summary.medium_count}, LOW={summary.low_count}, INFO={summary.info_count})",
    )
    result_table.add_row("Duration", f"{summary.duration_seconds:.2f}s")
    console.print(result_table)

    if output is not None and report_format.lower() != "none":
        rep_service = ReportService(db)
        formats = ["html", "json", "csv"] if report_format.lower() == "all" else [report_format.lower()]
        for fmt in formats:
            rep = rep_service.generate_report(scan_id=summary.id, fmt=fmt, output_dir=output)
            console.print(f"[green]Report saved ({fmt.upper()}):[/green] {rep.file_path}")

    if fail_on_critical and summary.critical_count > 0:
        console.print(f"[red]Exiting with code 2 because {summary.critical_count} CRITICAL finding(s) were detected.[/red]")
        raise typer.Exit(code=2)


@app.command()
def report(
    scan_id: str = typer.Argument(..., help="Completed scan ID."),
    format: str = typer.Option("html", "--format", "-f", help="Report format: html, json, csv, or all."),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output directory for report file."),
) -> None:
    """Export an HTML, JSON, or CSV audit report from a persisted scan."""
    cfg = get_app_config()
    db = DatabaseManager(cfg.resolved_db_path)
    rep_service = ReportService(db)
    formats = ["html", "json", "csv"] if format.lower() == "all" else [format.lower()]
    try:
        for fmt in formats:
            rep = rep_service.generate_report(scan_id=scan_id, fmt=fmt, output_dir=output)
            console.print(f"[green]Generated {fmt.upper()} report:[/green] {rep.file_path} ({rep.file_size_bytes} bytes)")
    except DataGateError as exc:
        console.print(f"[red]Report generation failed:[/red] {exc}")
        raise typer.Exit(code=1)


@app.command()
def compare(
    base_scan_id: str = typer.Argument(..., help="Baseline scan ID."),
    target_scan_id: str = typer.Argument(..., help="Target/newer scan ID."),
) -> None:
    """Compare two completed scans and summarize dataset changes."""
    cfg = get_app_config()
    db = DatabaseManager(cfg.resolved_db_path)
    comp_service = ComparisonService(db)
    try:
        comp = comp_service.compare_scans(base_scan_id=base_scan_id, target_scan_id=target_scan_id)
    except DataGateError as exc:
        console.print(f"[red]Comparison failed:[/red] {exc}")
        raise typer.Exit(code=1)

    s = comp.summary
    deltas = s["deltas"]
    table = Table(title="Dataset Scan Comparison")
    table.add_column("Metric", style="bold")
    table.add_column("Base")
    table.add_column("Target")
    table.add_column("Delta")
    table.add_row(
        "Images",
        str(s["base_scan"]["total_images"]),
        str(s["target_scan"]["total_images"]),
        f"{deltas['images_delta']:+d}",
    )
    table.add_row(
        "Annotations",
        str(s["base_scan"]["total_annotations"]),
        str(s["target_scan"]["total_annotations"]),
        f"{deltas['annotations_delta']:+d}",
    )
    table.add_row(
        "Issues",
        str(s["base_scan"]["total_issues"]),
        str(s["target_scan"]["total_issues"]),
        f"{deltas['issues_delta']:+d}",
    )
    table.add_row("Added Images", "-", "-", str(s["added_images_count"]))
    table.add_row("Removed Images", "-", "-", str(s["removed_images_count"]))
    table.add_row("Changed Hashes", "-", "-", str(s["changed_hashes_count"]))
    table.add_row("New Issues", "-", "-", str(s["new_issues_count"]))
    table.add_row("Resolved Issues", "-", "-", str(s["resolved_issues_count"]))
    console.print(table)


@app.command()
def scans(limit: int = typer.Option(20, "--limit", "-l", min=1, max=200)) -> None:
    """List recent scans stored in the local DataGate SQLite database."""
    cfg = get_app_config()
    db = DatabaseManager(cfg.resolved_db_path)
    rows = ScanService(db).list_scans(limit=limit)
    if not rows:
        console.print("[yellow]No scans recorded yet. Run `datagate scan <path>` first.[/yellow]")
        return

    table = Table(title="Recent DataGate Scans")
    table.add_column("Scan ID", style="cyan")
    table.add_column("Name")
    table.add_column("Format")
    table.add_column("Status")
    table.add_column("Images", justify="right")
    table.add_column("Issues", justify="right")
    table.add_column("Score", justify="right")
    for r in rows:
        table.add_row(
            r.id,
            r.name,
            r.format.upper(),
            r.status,
            str(r.total_images),
            str(r.total_issues),
            str(r.quality_score if r.quality_score is not None else "-"),
        )
    console.print(table)


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Host interface to bind (default 127.0.0.1)."),
    port: int = typer.Option(8420, "--port", "-p", min=1024, max=65535, help="Local port."),
    open_browser: bool = typer.Option(False, "--open-browser", help="Open browser UI automatically."),
) -> None:
    """Start the local DataGate API (and built web UI if available) on 127.0.0.1."""
    if host not in {"127.0.0.1", "localhost"}:
        console.print(
            "[bold yellow]Warning:[/bold yellow] Binding outside localhost exposes local dataset "
            "metadata APIs to the network. DataGate recommends keeping --host 127.0.0.1."
        )
    url = f"http://{host}:{port}"
    console.print(f"[bold green]Starting DataGate local service on {url}[/bold green]")
    console.print(f"OpenAPI Docs: {url}/api/docs")
    if open_browser:
        webbrowser.open(url)
    uvicorn.run(create_app(), host=host, port=port, log_level="info")


if __name__ == "__main__":
    sys.exit(app())
