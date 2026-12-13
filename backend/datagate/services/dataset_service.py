"""Dataset registry, directory inspection, and safe Windows folder selection."""

import subprocess
import sys
from pathlib import Path
from typing import List, Optional

from sqlalchemy import func, select

from datagate.config import get_app_config
from datagate.models import Dataset, Scan
from datagate.parsers import inspect_directory_layout
from datagate.schemas import (
    DatasetItemResponse,
    DirectoryPickerResponse,
    InspectPathResponse,
    SampleDatasetInfo,
)
from datagate.security.paths import validate_dataset_root
from datagate.storage import DatabaseManager


class DatasetService:
    """Manages local dataset records, disk existence checks, and safe directory browsing."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def list_datasets(self) -> List[DatasetItemResponse]:
        with self.db.session_scope() as session:
            datasets = session.execute(
                select(Dataset).order_by(Dataset.last_scan_at.desc().nullslast(), Dataset.created_at.desc())
            ).scalars().all()

            items: List[DatasetItemResponse] = []
            for ds in datasets:
                scan_count = session.execute(
                    select(func.count(Scan.id)).where(Scan.dataset_id == ds.id)
                ).scalar_one()
                latest_scan = session.execute(
                    select(Scan).where(Scan.dataset_id == ds.id).order_by(Scan.started_at.desc()).limit(1)
                ).scalar_one_or_none()

                exists = False
                try:
                    exists = Path(ds.root_path).is_dir()
                except OSError:
                    exists = False

                items.append(
                    DatasetItemResponse(
                        id=ds.id,
                        name=ds.name,
                        root_path=ds.root_path,
                        format=ds.format,
                        exists_on_disk=exists,
                        created_at=ds.created_at,
                        last_scan_at=ds.last_scan_at,
                        total_scans=int(scan_count or 0),
                        latest_scan_id=latest_scan.id if latest_scan else None,
                        latest_status=latest_scan.status if latest_scan else None,
                        latest_quality_score=latest_scan.quality_score if latest_scan else None,
                        latest_total_images=latest_scan.total_images if latest_scan else None,
                        latest_total_issues=latest_scan.total_issues if latest_scan else None,
                    )
                )
            return items

    def inspect_path(self, raw_path: str) -> InspectPathResponse:
        root = validate_dataset_root(raw_path)
        info = inspect_directory_layout(root)
        return InspectPathResponse(valid=True, **info)

    def list_sample_datasets(self) -> List[SampleDatasetInfo]:
        cfg = get_app_config()
        sample_root = cfg.project_root / "sample_data"
        if not sample_root.is_dir():
            return []

        descriptions = {
            "yolo_demo": ("yolo", "Synthetic YOLO object-detection sample with known defects (blur, duplicates, leakage, bad boxes)."),
            "coco_demo": ("coco", "Synthetic COCO JSON sample with missing images, dangling references, and invalid bounding boxes."),
            "unlabelled_demo": ("unlabelled", "Unlabelled image collection demonstrating integrity, blur, and duplicate scanning."),
        }

        samples: List[SampleDatasetInfo] = []
        for child in sorted(sample_root.iterdir()):
            if child.is_dir():
                fmt, desc = descriptions.get(
                    child.name,
                    ("yolo", f"Local sample dataset '{child.name}'."),
                )
                samples.append(
                    SampleDatasetInfo(
                        name=child.name,
                        path=str(child.resolve()),
                        format=fmt,
                        description=desc,
                    )
                )
        return samples

    def pick_local_directory(self, initial_dir: Optional[str] = None) -> DirectoryPickerResponse:
        """Open a native OS directory selection dialog on the local desktop machine.

        Runs tkinter inside an isolated short-lived subprocess so it never blocks or
        conflicts with FastAPI's asyncio event loop. Falls back gracefully in headless shells.
        """
        cfg = get_app_config()
        start_dir = str(cfg.project_root)
        if initial_dir:
            try:
                start_dir = str(validate_dataset_root(initial_dir))
            except Exception:
                pass

        picker_code = (
            "import tkinter as tk\n"
            "from tkinter import filedialog\n"
            "root = tk.Tk()\n"
            "root.withdraw()\n"
            "root.attributes('-topmost', True)\n"
            f"path = filedialog.askdirectory(initialdir={start_dir!r}, title='Select Dataset Directory for DataGate')\n"
            "root.destroy()\n"
            "print(path or '')\n"
        )
        try:
            proc = subprocess.run(
                [sys.executable, "-c", picker_code],
                capture_output=True,
                text=True,
                timeout=90,
            )
        except subprocess.TimeoutExpired:
            return DirectoryPickerResponse(
                selected=False,
                cancelled=True,
                message="Folder picker timed out; please enter the directory path directly.",
            )
        except OSError as exc:
            return DirectoryPickerResponse(
                selected=False,
                cancelled=False,
                message=f"Native folder dialog is unavailable in this environment ({exc}). Enter the path directly.",
            )

        if proc.returncode != 0:
            return DirectoryPickerResponse(
                selected=False,
                cancelled=False,
                message="Native folder picker could not open in this session; please paste the local directory path.",
            )

        chosen = (proc.stdout or "").strip()
        if not chosen:
            return DirectoryPickerResponse(selected=False, cancelled=True, message="Folder selection cancelled.")

        try:
            validated = validate_dataset_root(chosen)
        except Exception as exc:
            return DirectoryPickerResponse(
                selected=False,
                cancelled=False,
                message=str(exc),
            )

        return DirectoryPickerResponse(selected=True, path=str(validated), cancelled=False)
