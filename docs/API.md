# DataGate REST API Reference

Base URL (local default): `http://127.0.0.1:8420`  
Interactive OpenAPI docs: `http://127.0.0.1:8420/api/docs`

## Local Security Headers

When `DATAGATE_LOCAL_AUTH_ENABLED=true` (default):
- All requests must target `localhost` or `127.0.0.1` (`Host` header validated).
- Non-GET requests (`POST`, `PUT`, `DELETE`) require either `X-DataGate-Request: web-ui` (or `cli`) **or** `X-DataGate-Token: <session_token>` obtained from `GET /api/auth/session` (protected by CORS localhost origin checks).

---

## Endpoints

### `GET /api/health`
Returns service health, engine version, local mode, and telemetry status.

```json
{
  "status": "ok",
  "product": "DataGate",
  "version": "0.1.0",
  "engine": "DataGate Core Engine",
  "local_mode": true,
  "telemetry_enabled": false,
  "database_ready": true
}
```

### `GET /api/auth/session`
Returns `{ "local_auth_enabled": true, "session_token": "..." }` to authorized localhost clients.

### `GET /api/dashboard`
Aggregates real scan totals, latest open/critical counts, quality trend points, recent scans, and recent reports.

### `GET /api/datasets` & `GET /api/datasets/samples`
Lists registered local datasets (including `exists_on_disk` status) and built-in demonstration sample datasets.

### `POST /api/datasets/inspect-path`
Validates a local directory path and suggests dataset format and splits.

**Request:**
```json
{ "path": "D:\\DataGate\\sample_data\\yolo_demo" }
```

**Response (`200 OK`):**
```json
{
  "valid": true,
  "root_path": "D:\\DataGate\\sample_data\\yolo_demo",
  "suggested_format": "yolo",
  "sample_image_count": 19,
  "sample_txt_count": 18,
  "json_files": [],
  "yaml_files": ["data.yaml"],
  "detected_splits": ["test", "train", "val"],
  "inspection_truncated": false
}
```

### `POST /api/system/pick-directory`
Opens a native OS folder selection dialog on desktop environments and validates the selected path.

### `POST /api/scans`
Starts an asynchronous background scan and returns initial `ScanSummaryResponse` (`201 Created`).

**Request:**
```json
{
  "dataset_path": "D:\\DataGate\\sample_data\\yolo_demo",
  "scan_name": "YOLO Demo Audit",
  "dataset_format": "yolo",
  "workers": 4,
  "phash_max_distance": 8,
  "blur_laplacian_threshold": 100.0
}
```

### `GET /api/scans` & `GET /api/scans/{scan_id}`
Lists scans (optional `?status=completed`) or fetches full scan details including detector runs and skipped files.

### `GET /api/scans/{scan_id}/progress`
Returns live progress (`current_stage`, `current_detector`, `files_processed`, `total_files`, `progress_pct`, `elapsed_seconds`, `issues_found`, `skipped_count`).

### `POST /api/scans/{scan_id}/cancel`
Signals cooperative cancellation for an active scan without corrupting SQLite metadata.

### `GET /api/scans/{scan_id}/findings`
Query findings with optional filters: `severity`, `detector`, `category`, `split`, `class_name`, `search`, `limit`, `offset`.

### `GET /api/scans/{scan_id}/duplicates`
Returns exact SHA-256 and near-duplicate pHash groups (optional `?group_type=exact|near`).

### `GET /api/scans/{scan_id}/distribution`
Returns per-split and per-class image and annotation counts plus statistical limitation disclaimer.

### `GET /api/scans/{scan_id}/images`
Returns paginated image inspection metrics and quality summary (`resolution_buckets`, `mean_blur_score`, etc.).

### `GET /api/scans/{scan_id}/preview?path=...`
Safely renders a bounded JPEG thumbnail strictly for an image registered inside the scan's validated dataset root.

### `POST /api/comparisons` & `GET /api/comparisons`
Compares two completed scans (`{ "base_scan_id": "...", "target_scan_id": "..." }`) and persists version diffs.

### `POST /api/reports`, `GET /api/reports`, & `GET /api/reports/{report_id}`
Generates and downloads `html`, `json`, or `csv` reports (`?download=1` sets `Content-Disposition: attachment`).

### `GET /api/settings` & `PUT /api/settings`
Reads and updates persisted SQLite application defaults (workers, thresholds, reports directory, theme).

---

## Error Responses

Errors follow a consistent JSON shape:
```json
{
  "error": "invalid_dataset_path",
  "detail": "Dataset directory does not exist: D:\\missing"
}
```
Common HTTP status codes: `400` (invalid dataset path/format/comparison), `401` (missing local auth/CSRF header), `403` (path traversal, blocked host/origin, symlink escape), `404` (scan or report not found), `422` (Pydantic field validation error).
