# DataGate User Guide

## 1. Creating a Dataset Scan

1. Open DataGate (`http://127.0.0.1:8420` or `http://127.0.0.1:5173`) and click **New Scan**.
2. **Step 1 — Dataset Location**: Click **Browse Local Folder** (native Windows dialog) or paste a local folder path and click **Inspect**. You can also click a built-in synthetic sample dataset (`yolo_demo`, `coco_demo`, `unlabelled_demo`) to explore DataGate safely.
3. **Step 2 — Dataset Type**: Choose `YOLO`, `COCO`, or `Unlabelled` (auto-suggested from folder inspection).
4. **Step 3 — Splits & Class Map**: Verify `train`, `val`, and `test` folder names. For YOLO datasets without `data.yaml` or `classes.txt`, optionally enter `id: name` mappings.
5. **Step 4 & 5 — Detectors & Thresholds**: Toggle individual detectors and adjust thresholds (e.g., pHash Hamming distance, Laplacian blur threshold, minimum width/height, aspect ratio, worker threads).
6. **Step 6 & 7 — Review & Launch**: Confirm settings and launch the scan. Monitor live progress on the execution screen or click **Cancel Scan** at any time.

## 2. Interpreting Findings

Every finding includes two key indicators:
- **Severity (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `INFO`)**: Indicates potential downstream impact on training stability or evaluation validity.
- **Certainty (`DETERMINISTIC`, `HEURISTIC`, `REVIEW_RECOMMENDED`)**:
  - **Deterministic**: Verified structural/mathematical facts (e.g., zero-byte file, corrupted JPEG bitstream, identical SHA-256 hash, bounding box coordinates outside `[0, 1]`).
  - **Heuristic / Review Recommended**: Quantitative indicators (e.g., Laplacian blur variance, perceptual pHash similarity, extreme box size, class count imbalance). **Always inspect visual previews before removing heuristic matches**—for example, clear blue skies or sequential camera frames can trigger low Laplacian scores or similar perceptual hashes legitimately.

## 3. Generating & Exporting Reports

Inside any completed scan's **Reports** tab (or the global **Reports** page):
- **HTML**: Self-contained offline audit report suitable for sharing with ML leads or archiving alongside model weights.
- **JSON**: Machine-readable full audit payload including detector versions, configuration, and limitations.
- **CSV**: Flat findings table safe to open in Excel or LibreOffice Calc (spreadsheet formula injection escaped).

## 4. Comparing Dataset Versions

1. Navigate to **Comparisons**.
2. Select a **Baseline Scan (Version A)** and a **Target Scan (Version B)** from completed scans.
3. Click **Compare Versions** to review image count deltas, byte size changes, added/removed images, modified file SHA-256 hashes, annotation count diffs, newly introduced issues, resolved issues, and class distribution changes.
