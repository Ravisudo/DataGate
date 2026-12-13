# DataGate

[![CI](https://github.com/Ravisudo/DataGate/actions/workflows/ci.yml/badge.svg)](https://github.com/Ravisudo/DataGate/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-20232A?logo=react&logoColor=61DAFB)
![License](https://img.shields.io/badge/License-MIT-blue.svg)

**Find data problems before they become AI problems.**

DataGate is a local-first AI Dataset Quality Intelligence Platform designed to audit computer-vision datasets before training or evaluation. It discovers detectable file corruption, exact and perceptual near-duplicates, image quality anomalies, YOLO and COCO annotation defects, class distribution imbalances, and cross-split leakage—all on standard CPU hardware without uploading your data to any cloud service.

> **Important Scope Notice:** DataGate detects measurable file, structural, geometric, and heuristic anomalies to support engineering review. It does not guarantee model convergence, training accuracy, or semantic correctness of ground-truth labels.

---

## Core Features (Release 1 MVP)

- **Supported Image Formats**: `.jpg`, `.jpeg`, `.png`, `.webp`
- **Supported Dataset Formats**:
  - **YOLO Object Detection** (`<split>/images` + `<split>/labels`, `images/<split>` + `labels/<split>`, or flat sibling layouts, with `data.yaml` / `classes.txt` / custom class maps)
  - **COCO JSON Object Detection** (single or split COCO `.json` files)
  - **Unlabelled Image Collections**
- **8 Independent CPU Quality Detectors**:
  1. `file_integrity` — Zero-byte images, corrupted/truncated bitstreams, invalid dimensions, oversized files, unsupported extensions, unsafe symlinks, missing referenced images, missing annotation files.
  2. `exact_duplicates` — Streaming chunked SHA-256 duplicate grouping.
  3. `near_duplicates` — 64-bit 2D-DCT perceptual hashing (pHash) with configurable Hamming distance thresholds (marked as heuristic).
  4. `image_quality` — Resolution checks, extreme aspect ratios, channel/grayscale checks, exposure heuristics, and Laplacian variance blur heuristics.
  5. `annotation_validation` — Malformed JSON/lines, invalid class IDs, unmapped classes, out-of-bounds or zero-area bounding boxes, empty/orphan label files, COCO dimension mismatches.
  6. `annotation_anomaly` — Tiny/full-frame boxes, duplicate boxes on the same image, and COCO area inconsistencies (marked as review recommendations).
  7. `class_distribution` — Per-split example and annotation counts, imbalance ratios (explicitly distinguished from semantic bias), and missing split classes.
  8. `dataset_leakage` — Exact SHA-256 matches, perceptual pHash overlap, and repeated identifiers across `train` / `val` / `test` splits.
- **Version Comparisons**: Diff any two completed scans for added/removed images, changed SHA-256 hashes, annotation deltas, new/resolved findings, and class distribution changes.
- **Reproducible Reports**: Export self-contained **HTML**, structured **JSON**, and formula-safe **CSV** audit reports.
- **Unified Engine (Web UI + CLI)**: The React dashboard and `datagate` CLI share the exact same Python scanning core.
- **Local-First Security**: Binds to `127.0.0.1`, runs strictly read-only on your dataset directories, disables telemetry, and enforces path traversal & symlink-escape checks.

---

## Quick Start (Windows 11)

See [docs/INSTALLATION.md](docs/INSTALLATION.md) for full details.

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install backend engine and CLI
pip install -e .\backend[dev] -e .\cli

# 3. Install frontend dependencies and build web UI
cd apps\web
npm install
npm run build
cd ..\..

# 4. Generate synthetic sample datasets (optional, for testing/exploration)
python scripts\generate_sample_data.py

# 5. Run diagnostics
datagate doctor
```

---

## Starting the Application

### Option A: Production-like Single Local Server (`datagate serve`)
After running `npm run build` in `apps/web`, start the combined local server:

```powershell
datagate serve --open-browser
```

Open `http://127.0.0.1:8420` in your browser (OpenAPI docs at `http://127.0.0.1:8420/api/docs`).

### Option B: Development Mode (Hot-Reload Frontend + FastAPI Backend)
Run the helper script or two terminals:

```powershell
.\scripts\run-dev.ps1
```

Or manually:
- Terminal 1 (Backend): `uvicorn datagate.api.app:app --host 127.0.0.1 --port 8420 --reload`
- Terminal 2 (Frontend): `cd apps\web; npm run dev` -> open `http://127.0.0.1:5173`

---

## CLI Usage & Example Commands

```powershell
datagate --help
datagate version
datagate doctor

# Scan a YOLO dataset and export HTML, JSON, and CSV reports
datagate scan "D:\DataGate\sample_data\yolo_demo" --format yolo --output "D:\DataGate\reports" --report-format all

# Scan a COCO dataset and fail with exit code 2 if CRITICAL issues exist
datagate scan "D:\DataGate\sample_data\coco_demo" --format coco --fail-on-critical

# List past scans and generate a standalone report
datagate scans
datagate report <scan-id> --format html --output .\reports

# Compare two completed scans
datagate compare <base-scan-id> <target-scan-id>
```

---

## Capturing Product Screenshots

To capture clean screenshots for documentation or release notes:
1. Run `python scripts\generate_sample_data.py`.
2. Start the server with `datagate serve --open-browser`.
3. Capture the Landing Page (`/`), New Scan Wizard (`/app/scans/new`), Scan Results Overview & Issues (`/app/scans/<id>`), and Dataset Comparisons (`/app/comparisons`) at `1440x900`.

---

## Measured Local CPU Performance

Measured with `python scripts/benchmark.py` on Windows 11 (`12th Gen Intel(R) Core(TM) i5-12500H`, 12 cores / 16 logical processors, 16 GB RAM, 4 worker threads, hash cache disabled, 640x480 JPEG YOLO datasets):

- **50 images**: 0.92s (54.1 images/s)
- **200 images**: 3.27s (61.1 images/s)
- **500 images**: 7.66s (65.3 images/s)

---

## Known Limitations

- **Image & Detection Scope (Release 1)**: Supports `.jpg`, `.jpeg`, `.png`, and `.webp` images with YOLO object detection, COCO JSON object detection, and unlabelled image pools. Segmentation polygons/masks, video, audio, and document datasets are deferred to future releases.
- **Heuristic Signals**: Laplacian variance blur, brightness/exposure checks, pHash near-duplicates, and class imbalance ratios are quantitative heuristics and require human review before discarding training data.
- **No Semantic Ground-Truth Verification**: DataGate validates annotation coordinates, syntax, and schemas—it does not run object-detection ML models to verify whether a bounding box label semantically matches pixels.
- **Windows Folder Picker in Headless Sessions**: The native OS directory dialog uses `tkinter.filedialog`; in headless/SSH sessions without a desktop display, users should paste or type the local directory path directly.

---

## Documentation Index

- [Architecture](docs/ARCHITECTURE.md)
- [Installation Guide](docs/INSTALLATION.md)
- [User Guide](docs/USER_GUIDE.md)
- [REST API Reference](docs/API.md)
- [Security & Privacy Policy](docs/SECURITY.md)
- [Product Roadmap](docs/ROADMAP.md)

---

## Author & License

Built and maintained by **Ravi Kumar** (`@Ravisudo`) — AI / ML Engineer & Data Analyst  
- **GitHub:** [github.com/Ravisudo](https://github.com/Ravisudo)
- **LinkedIn:** [linkedin.com/in/ravi-kumar-1217b8321](https://www.linkedin.com/in/ravi-kumar-1217b8321/)
- **License:** [MIT](LICENSE)
