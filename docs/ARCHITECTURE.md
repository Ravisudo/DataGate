# DataGate Architecture

DataGate is built as a **local-first modular monolith** optimized for reliability, low memory footprint, and independent maintainability on CPU-only developer hardware.

## High-Level System Architecture

```
+-----------------------------------------------------------------------+
|                       Frontend Layer (apps/web)                       |
|   React 18 + TypeScript + Vite + Tailwind CSS + Recharts + Lucide     |
|   Landing | Dashboard | 7-Step Wizard | Live Run | Audit | Compare    |
+-----------------------------------+-----------------------------------+
                                    | HTTP/JSON (127.0.0.1 only)
                                    | X-DataGate-Request + Session Token
+-----------------------------------v-----------------------------------+
|                     Backend API Layer (datagate/api)                  |
|   FastAPI + Pydantic v2 + LocalSecurityMiddleware (Host/Origin/CSRF)  |
+-----------------------------------+-----------------------------------+
                                    |
+-----------------------------------v-----------------------------------+
|                      Service Layer (datagate/services)                |
|   ScanService | ComparisonService | ReportService | DatasetService    |
|   SettingsService | DashboardService                                  |
+------+----------------------------+----------------------------+------+
       |                            |                            |
       v                            v                            v
+------+-------------+   +----------+----------+   +-------------+------+
| Scanning Engine    |   | Report Engine       |   | Persistence Layer  |
| (datagate/scanners)|   | (datagate/reports)  |   | (SQLite + WAL)     |
| - Discovery        |   | - Jinja2 HTML       |   | - Datasets & Scans |
| - ThreadPool       |   | - JSON              |   | - Findings         |
| - Image Inspector  |   | - Formula-safe CSV  |   | - Duplicate Groups |
+------+-------------+   +---------------------+   | - Hash Cache       |
       |                                           +--------------------+
       +--> Format Parsers (datagate/parsers): YOLO | COCO | Unlabelled
       +--> Quality Detectors (datagate/detectors): 8 Modular Detectors
```

The **DataGate CLI** (`cli/datagate_cli/main.py`) invokes the exact same `ScanService`, `ComparisonService`, `ReportService`, and `run_scan_pipeline` modules directly—there is no duplicate scanning logic.

## Layer Responsibilities

1. **Frontend Presentation (`apps/web/src/`)**
   - Strictly presentation, filtering, chart rendering, and user workflows.
   - Communicates exclusively with `/api/*` via `services/api.ts` using local session tokens.
2. **Backend API (`backend/datagate/api/`)**
   - Request/response validation with Pydantic schemas.
   - Enforces `LocalSecurityMiddleware` (localhost Host check, allowed localhost Origins, mutating request protection).
   - Serves bounded thumbnail previews via `GET /api/scans/{scan_id}/preview` strictly scoped inside registered dataset roots.
3. **Service Layer (`backend/datagate/services/`)**
   - Coordinates background scan threads, progress persistence, cooperative cancellation, version comparisons, report files, and settings.
4. **Scanning Engine (`backend/datagate/scanners/`)**
   - `discovery.py`: Walks local directories with `os.walk(..., followlinks=False)` and checks symlinks against root boundaries.
   - `image_inspector.py`: Streaming 64 KB SHA-256 hashing, Pillow bitstream decode with `MAX_IMAGE_PIXELS` protection, grayscale/color metrics, OpenCV Laplacian variance blur scoring, and 64-bit 2D-DCT pHash computation.
   - `pipeline.py`: Bounded `ThreadPoolExecutor` execution, hash-cache reuse, progress callbacks, and cooperative `CancellationToken`.
5. **Dataset Format Parsers (`backend/datagate/parsers/`)**
   - Abstract `DatasetFormatParser` base class and `registry.py` enabling future formats (segmentation, audio, video, multimodal) without rewriting detectors.
6. **Modular Detectors (`backend/datagate/detectors/`)**
   - Independent `BaseDetector` implementations returning uniform `DetectorFinding` objects with `issue_id`, `severity`, `certainty`, `evidence`, `why_flagged`, `possible_consequences`, and `recommended_next_step`.
7. **Storage (`backend/datagate/models/` & `datagate/storage/`)**
   - SQLite in WAL mode (`PRAGMA foreign_keys=ON`, `busy_timeout=5000`) storing metadata, file paths, hashes, findings, duplicate groups, distributions, comparisons, reports, settings, and `file_hash_cache`. Never stores raw image binaries.
8. **Security (`backend/datagate/security/`)**
   - Path validation (`validate_dataset_root`, `safe_resolve_within`), symlink-escape prevention, log sanitization, and local API protection.

## Scan Data Flow

1. User enters or picks a local folder -> `POST /api/datasets/inspect-path` validates root and hints format/splits.
2. User starts scan -> `POST /api/scans` creates `Dataset`, `Scan`, and `ScanProgressRecord` rows and spawns a daemon worker thread.
3. Pipeline loads existing `(canonical_path, size, mtime_ns)` hashes from `file_hash_cache`, discovers files, inspects images concurrently, parses YOLO/COCO annotations, and runs selected detectors.
4. Progress updates stream to `scan_progress` while checking `CancellationToken`.
5. Upon completion, results persist atomically to SQLite and the frontend loads `/app/scans/{scan_id}`.
