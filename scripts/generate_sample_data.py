"""Generate deterministic synthetic sample datasets in sample_data/ for local demonstration and QA."""

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter


def _make_textured_image(width: int, height: int, seed: int, blur: bool = False) -> Image.Image:
    """Create a deterministic textured synthetic image with sharp geometric edges."""
    bg = ((seed * 53) % 200, (seed * 97) % 200, (seed * 131) % 200)
    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)
    mode = seed % 4
    if mode == 0:
        for k in range(5):
            x0 = (k * width) // 6
            y0 = ((k + seed) % 4) * (height // 5)
            draw.rectangle(
                [x0, y0, min(width - 1, x0 + width // 5), min(height - 1, y0 + height // 3)],
                fill=(240, 220, 40),
                outline=(10, 10, 10),
            )
        draw.line([0, 0, width - 1, height - 1], fill=(255, 255, 255), width=3)
    elif mode == 1:
        step = max(16, height // 8)
        for y in range(0, height, step):
            if (y // step) % 2 == 0:
                draw.rectangle([width // 3, y, width - 1, min(height - 1, y + height // 10)], fill=(20, 230, 180))
        draw.line([width - 1, 0, 0, height - 1], fill=(255, 60, 60), width=4)
    elif mode == 2:
        cx = width // 4 + (seed * 23) % (width // 2)
        cy = height // 4 + (seed * 19) % (height // 2)
        for r in range(min(width, height) // 2, 10, -max(12, min(width, height) // 10)):
            col = (245, 245, 245) if (r // 12) % 2 == 0 else (30, 40, 200)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col, outline=(0, 0, 0))
    else:
        draw.rectangle([0, 0, width // 2, height // 2], fill=(235, 235, 235))
        draw.rectangle([width // 2, height // 2, width - 1, height - 1], fill=(240, 120, 30))
        for x in range(0, width, max(20, width // 10)):
            draw.line([x, 0, x, height - 1], fill=(20, 20, 20), width=2)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(radius=6.0))
    return img


def generate_yolo_demo(base_dir: Path) -> None:
    root = base_dir / "yolo_demo"
    for split in ("train", "val", "test"):
        (root / split / "images").mkdir(parents=True, exist_ok=True)
        (root / split / "labels").mkdir(parents=True, exist_ok=True)

    (root / "data.yaml").write_text(
        "names:\n  0: vehicle\n  1: pedestrian\n  2: traffic_sign\n  3: cyclist\n",
        encoding="utf-8",
    )

    # Clean training samples (mostly vehicle & pedestrian)
    for i in range(1, 9):
        img = _make_textured_image(640, 480, seed=i)
        img.save(root / "train" / "images" / f"scene_{i:03d}.jpg", format="JPEG", quality=92)
        lines = [
            f"0 0.45 0.50 0.25 0.30",
            f"0 0.75 0.52 0.18 0.24",
        ]
        if i % 3 == 0:
            lines.append("1 0.22 0.60 0.10 0.28")
        (root / "train" / "labels" / f"scene_{i:03d}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 1. Exact duplicate inside train + Cross-split exact duplicate in val (leakage!)
    dup_img = _make_textured_image(640, 480, seed=101)
    dup_img.save(root / "train" / "images" / "dup_source.jpg", format="JPEG", quality=90)
    raw_bytes = (root / "train" / "images" / "dup_source.jpg").read_bytes()
    (root / "train" / "images" / "dup_copy_train.jpg").write_bytes(raw_bytes)
    (root / "val" / "images" / "dup_leaked_val.jpg").write_bytes(raw_bytes)
    for p in (
        root / "train" / "labels" / "dup_source.txt",
        root / "train" / "labels" / "dup_copy_train.txt",
        root / "val" / "labels" / "dup_leaked_val.txt",
    ):
        p.write_text("0 0.50 0.50 0.30 0.30\n", encoding="utf-8")

    # 2. Near-duplicate across train & test (recompressed + slightly darker)
    near_base = _make_textured_image(640, 480, seed=202)
    near_base.save(root / "train" / "images" / "near_a.png", format="PNG")
    near_base.resize((600, 450)).save(root / "test" / "images" / "near_b.jpg", format="JPEG", quality=75)
    (root / "train" / "labels" / "near_a.txt").write_text("1 0.40 0.40 0.20 0.40\n", encoding="utf-8")
    (root / "test" / "labels" / "near_b.txt").write_text("1 0.40 0.40 0.20 0.40\n", encoding="utf-8")

    # 3. Blurry image + low-resolution image in val
    _make_textured_image(640, 480, seed=303, blur=True).save(root / "val" / "images" / "blurry_frame.jpg", format="JPEG")
    (root / "val" / "labels" / "blurry_frame.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")

    _make_textured_image(40, 40, seed=304).save(root / "val" / "images" / "tiny_40x40.png", format="PNG")
    (root / "val" / "labels" / "tiny_40x40.txt").write_text("2 0.5 0.5 0.4 0.4\n", encoding="utf-8")

    # 4. Corrupted image & invalid bounding boxes & missing label & orphan label
    (root / "train" / "images" / "corrupt_header.jpg").write_bytes(b"NOT_A_VALID_JPEG_STREAM_12345")
    (root / "train" / "labels" / "corrupt_header.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")

    _make_textured_image(640, 480, seed=401).save(root / "train" / "images" / "bad_boxes.jpg", format="JPEG")
    (root / "train" / "labels" / "bad_boxes.txt").write_text(
        "0 1.25 0.50 0.30 0.30\n"
        "1 0.50 0.50 0.0 0.20\n"
        "9 0.50 0.50 0.20 0.20\n",
        encoding="utf-8",
    )

    _make_textured_image(640, 480, seed=402).save(root / "test" / "images" / "missing_label.webp", format="WEBP")
    _make_textured_image(640, 480, seed=403).save(root / "test" / "images" / "empty_label.jpg", format="JPEG")
    (root / "test" / "labels" / "empty_label.txt").write_text("", encoding="utf-8")
    (root / "test" / "labels" / "orphan_only.txt").write_text("0 0.3 0.3 0.2 0.2\n", encoding="utf-8")


def generate_coco_demo(base_dir: Path) -> None:
    root = base_dir / "coco_demo"
    (root / "images").mkdir(parents=True, exist_ok=True)
    (root / "annotations").mkdir(parents=True, exist_ok=True)

    for idx in range(1, 5):
        _make_textured_image(640, 480, seed=500 + idx).save(root / "images" / f"img_{idx:03d}.jpg", format="JPEG")

    coco = {
        "images": [
            {"id": 1, "file_name": "img_001.jpg", "width": 640, "height": 480},
            {"id": 2, "file_name": "img_002.jpg", "width": 640, "height": 480},
            {"id": 3, "file_name": "img_003.jpg", "width": 800, "height": 600},  # declared mismatch!
            {"id": 4, "file_name": "img_004.jpg", "width": 640, "height": 480},
            {"id": 5, "file_name": "missing_file.jpg", "width": 640, "height": 480},  # missing on disk!
        ],
        "categories": [
            {"id": 1, "name": "defect"},
            {"id": 2, "name": "scratch"},
        ],
        "annotations": [
            {"id": 101, "image_id": 1, "category_id": 1, "bbox": [50, 60, 120, 80], "area": 9600},
            {"id": 102, "image_id": 2, "category_id": 2, "bbox": [600, 420, 90, 90], "area": 8100},  # out of bounds!
            {"id": 103, "image_id": 3, "category_id": 1, "bbox": [10, 10, 0, 50], "area": 0},  # zero width!
            {"id": 104, "image_id": 999, "category_id": 1, "bbox": [20, 20, 40, 40], "area": 1600},  # dangling image_id!
            {"id": 105, "image_id": 4, "category_id": 77, "bbox": [20, 20, 60, 60], "area": 3600},  # unknown category!
        ],
    }
    (root / "annotations" / "instances_default.json").write_text(json.dumps(coco, indent=2), encoding="utf-8")


def generate_unlabelled_demo(base_dir: Path) -> None:
    root = base_dir / "unlabelled_demo"
    root.mkdir(parents=True, exist_ok=True)
    for i in range(1, 5):
        _make_textured_image(512, 512, seed=700 + i).save(root / f"sample_{i:02d}.png", format="PNG")
    # Include one blurry + one exact duplicate
    _make_textured_image(512, 512, seed=799, blur=True).save(root / "sample_blur.png", format="PNG")
    (root / "sample_01_dup.png").write_bytes((root / "sample_01.png").read_bytes())


def main() -> None:
    base_dir = Path(__file__).resolve().parents[1] / "sample_data"
    base_dir.mkdir(parents=True, exist_ok=True)
    generate_yolo_demo(base_dir)
    generate_coco_demo(base_dir)
    generate_unlabelled_demo(base_dir)
    print(f"Generated sample datasets in {base_dir}")


if __name__ == "__main__":
    main()
