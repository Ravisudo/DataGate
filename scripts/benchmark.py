"""CPU-only benchmark script measuring DataGate scan throughput on synthetic YOLO datasets."""

import platform
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw

from datagate.core.enums import DatasetFormat
from datagate.core.types import ScanConfigData
from datagate.scanners import run_scan_pipeline


def _build_synthetic_yolo(root: Path, count: int) -> None:
    (root / "train" / "images").mkdir(parents=True, exist_ok=True)
    (root / "train" / "labels").mkdir(parents=True, exist_ok=True)
    (root / "val" / "images").mkdir(parents=True, exist_ok=True)
    (root / "val" / "labels").mkdir(parents=True, exist_ok=True)
    (root / "data.yaml").write_text("names:\n  0: obj_a\n  1: obj_b\n", encoding="utf-8")

    for i in range(count):
        split = "train" if i % 5 != 0 else "val"
        img = Image.new("RGB", (640, 480), (40 + (i % 100), 70, 110))
        draw = ImageDraw.Draw(img)
        draw.rectangle([40 + (i % 80), 40, 260, 260], fill=(220, 180, 60), outline=(255, 255, 255))
        img.save(root / split / "images" / f"img_{i:04d}.jpg", format="JPEG", quality=88)
        (root / split / "labels" / f"img_{i:04d}.txt").write_text(
            f"{i % 2} 0.5 0.5 0.3 0.3\n", encoding="utf-8"
        )


def main() -> None:
    print(f"Hardware: {platform.processor()} | Python {platform.python_version()} | OS: {platform.platform()}")
    for size in (50, 200, 500):
        with tempfile.TemporaryDirectory() as tmp:
            ds_root = Path(tmp) / f"bench_{size}"
            _build_synthetic_yolo(ds_root, size)
            cfg = ScanConfigData(
                dataset_path=str(ds_root),
                scan_name=f"bench-{size}",
                dataset_format=DatasetFormat.YOLO,
                workers=4,
                use_hash_cache=False,
            )
            t0 = time.perf_counter()
            res = run_scan_pipeline(scan_id=f"bench-{size}", config=cfg)
            elapsed = time.perf_counter() - t0
            ips = size / elapsed if elapsed > 0 else 0.0
            print(
                f"Dataset={size} images (640x480 JPEG) | Wall={elapsed:.2f}s | "
                f"Throughput={ips:.1f} img/s | Findings={len(res.findings)}"
            )


if __name__ == "__main__":
    main()
