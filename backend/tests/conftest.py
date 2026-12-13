"""Shared pytest fixtures and deterministic synthetic dataset builders."""

import json
from pathlib import Path
from typing import Dict

import pytest
from PIL import Image, ImageDraw, ImageFilter


def make_sharp_image(path: Path, width: int = 320, height: int = 240, seed: int = 1, fmt: str = "JPEG") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    bg = ((seed * 53) % 200, (seed * 97) % 200, (seed * 131) % 200)
    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)
    mode = seed % 4
    if mode == 0:
        # Left-heavy blocks + diagonal
        for k in range(5):
            x0 = (k * width) // 6
            y0 = ((k + seed) % 4) * (height // 5)
            draw.rectangle([x0, y0, min(width - 1, x0 + width // 5), min(height - 1, y0 + height // 3)], fill=(240, 220, 40), outline=(10, 10, 10))
        draw.line([0, 0, width - 1, height - 1], fill=(255, 255, 255), width=3)
    elif mode == 1:
        # Right-heavy stripes + inverted diagonal
        for y in range(0, height, max(12, height // 8)):
            if (y // max(12, height // 8)) % 2 == 0:
                draw.rectangle([width // 3, y, width - 1, min(height - 1, y + height // 10)], fill=(20, 230, 180))
        draw.line([width - 1, 0, 0, height - 1], fill=(255, 60, 60), width=4)
    elif mode == 2:
        # High-contrast concentric rings shifted by seed
        cx = width // 4 + (seed * 23) % (width // 2)
        cy = height // 4 + (seed * 19) % (height // 2)
        for r in range(min(width, height) // 2, 8, -max(10, min(width, height) // 10)):
            col = (245, 245, 245) if (r // 10) % 2 == 0 else (30, 40, 200)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col, outline=(0, 0, 0))
    else:
        # Quadrant grid with crisp high-frequency edges
        draw.rectangle([0, 0, width // 2, height // 2], fill=(235, 235, 235))
        draw.rectangle([width // 2, height // 2, width - 1, height - 1], fill=(240, 120, 30))
        for x in range(0, width, max(16, width // 10)):
            draw.line([x, 0, x, height - 1], fill=(20, 20, 20), width=2)
    img.save(path, format=fmt)


def make_blurry_image(path: Path, width: int = 320, height: int = 240, seed: int = 99) -> None:
    make_sharp_image(path, width=width, height=height, seed=seed, fmt="PNG")
    with Image.open(path) as im:
        blurred = im.filter(ImageFilter.GaussianBlur(radius=8.0))
        blurred.save(path, format="PNG")


def snapshot_tree_hashes(root: Path) -> Dict[str, bytes]:
    """Snapshot relative paths and exact bytes of every file in a dataset to assert read-only safety."""
    snap: Dict[str, bytes] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            snap[p.relative_to(root).as_posix()] = p.read_bytes()
    return snap


@pytest.fixture
def yolo_test_dataset(tmp_path: Path) -> Path:
    root = tmp_path / "yolo_qa"
    for split in ("train", "val", "test"):
        (root / split / "images").mkdir(parents=True, exist_ok=True)
        (root / split / "labels").mkdir(parents=True, exist_ok=True)

    (root / "data.yaml").write_text("names:\n  0: car\n  1: person\n  2: sign\n", encoding="utf-8")

    # 12 clean car samples + 1 person sample (for >=10:1 imbalance ratio)
    for i in range(1, 13):
        make_sharp_image(root / "train" / "images" / f"car_{i:02d}.jpg", seed=i)
        (root / "train" / "labels" / f"car_{i:02d}.txt").write_text("0 0.5 0.5 0.3 0.3\n", encoding="utf-8")

    make_sharp_image(root / "val" / "images" / "val_person.png", seed=40, fmt="PNG")
    (root / "val" / "labels" / "val_person.txt").write_text("1 0.5 0.5 0.2 0.4\n", encoding="utf-8")

    # Exact duplicate in same split + cross-split exact duplicate in test
    make_sharp_image(root / "train" / "images" / "dup_orig.jpg", seed=55)
    dup_bytes = (root / "train" / "images" / "dup_orig.jpg").read_bytes()
    (root / "train" / "images" / "dup_same_split.jpg").write_bytes(dup_bytes)
    (root / "test" / "images" / "dup_cross_split.jpg").write_bytes(dup_bytes)
    for lbl in (
        root / "train" / "labels" / "dup_orig.txt",
        root / "train" / "labels" / "dup_same_split.txt",
        root / "test" / "labels" / "dup_cross_split.txt",
    ):
        lbl.write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")

    # Near duplicate (recompressed JPEG at lower quality & slight resize across train & val)
    make_sharp_image(root / "train" / "images" / "near_src.png", width=400, height=300, seed=77, fmt="PNG")
    with Image.open(root / "train" / "images" / "near_src.png") as im:
        im.resize((360, 270)).save(root / "val" / "images" / "near_recomp.jpg", format="JPEG", quality=65)
    (root / "train" / "labels" / "near_src.txt").write_text("0 0.4 0.4 0.2 0.2\n", encoding="utf-8")
    (root / "val" / "labels" / "near_recomp.txt").write_text("0 0.4 0.4 0.2 0.2\n", encoding="utf-8")

    # Corrupted & zero-byte images
    (root / "train" / "images" / "zero.jpg").write_bytes(b"")
    (root / "train" / "labels" / "zero.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    (root / "train" / "images" / "corrupt.jpg").write_bytes(b"CORRUPT_HEADER_BYTES")
    (root / "train" / "labels" / "corrupt.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")

    # Blurry & low-res & extreme aspect ratio
    make_blurry_image(root / "val" / "images" / "blurry.png", seed=88)
    (root / "val" / "labels" / "blurry.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")

    make_sharp_image(root / "val" / "images" / "tiny.png", width=32, height=32, seed=89, fmt="PNG")
    (root / "val" / "labels" / "tiny.txt").write_text("0 0.5 0.5 0.3 0.3\n", encoding="utf-8")

    make_sharp_image(root / "test" / "images" / "wide.webp", width=800, height=80, seed=90, fmt="WEBP")
    (root / "test" / "labels" / "wide.txt").write_text("0 0.5 0.5 0.2 0.4\n", encoding="utf-8")

    # Annotation defects: out of range, zero-area, malformed line, unmapped class, tiny box
    make_sharp_image(root / "train" / "images" / "bad_anns.jpg", seed=91)
    (root / "train" / "labels" / "bad_anns.txt").write_text(
        "0 1.40 0.50 0.20 0.20\n"
        "0 0.50 0.50 0.00 0.20\n"
        "9 0.50 0.50 0.20 0.20\n"
        "bad line tokens\n"
        "0 0.50 0.50 0.002 0.002\n",
        encoding="utf-8",
    )

    # Missing label, empty label, orphan label, unsupported file extension
    make_sharp_image(root / "test" / "images" / "no_label.jpg", seed=92)
    make_sharp_image(root / "test" / "images" / "empty_label.jpg", seed=93)
    (root / "test" / "labels" / "empty_label.txt").write_text("", encoding="utf-8")
    (root / "test" / "labels" / "orphan_only.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    (root / "train" / "images" / "unsupported.bmp").write_bytes(b"BM_FAKE_BMP")

    return root


@pytest.fixture
def coco_test_dataset(tmp_path: Path) -> Path:
    root = tmp_path / "coco_qa"
    (root / "images").mkdir(parents=True, exist_ok=True)
    (root / "annotations").mkdir(parents=True, exist_ok=True)

    make_sharp_image(root / "images" / "a.jpg", width=320, height=240, seed=11)
    make_sharp_image(root / "images" / "b.jpg", width=320, height=240, seed=12)
    make_sharp_image(root / "images" / "unreferenced.jpg", width=320, height=240, seed=13)

    coco = {
        "images": [
            {"id": 1, "file_name": "a.jpg", "width": 320, "height": 240},
            {"id": 2, "file_name": "b.jpg", "width": 640, "height": 480},  # dim mismatch
            {"id": 3, "file_name": "missing.jpg", "width": 320, "height": 240},  # missing file
            {"id": 2, "file_name": "dup_id.jpg", "width": 320, "height": 240},  # duplicate image id
        ],
        "categories": [
            {"id": 1, "name": "defect"},
            {"id": 1, "name": "duplicate_cat"},
        ],
        "annotations": [
            {"id": 10, "image_id": 1, "category_id": 1, "bbox": [10, 10, 80, 60], "area": 4800},
            {"id": 11, "image_id": 1, "category_id": 1, "bbox": [290, 200, 60, 60], "area": 3600},  # out of bounds
            {"id": 12, "image_id": 2, "category_id": 99, "bbox": [10, 10, 0, 20], "area": 0},  # bad cat + zero width
            {"id": 13, "image_id": 999, "category_id": 1, "bbox": [10, 10, 20, 20], "area": 400},  # dangling image_id
        ],
    }
    (root / "annotations" / "instances.json").write_text(json.dumps(coco), encoding="utf-8")
    return root
