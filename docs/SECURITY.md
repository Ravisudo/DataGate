# DataGate Security & Privacy Policy

## Local-First Architecture

DataGate is engineered so sensitive proprietary training datasets never leave the user's workstation:

1. **Localhost Binding (`127.0.0.1`)**: The backend service binds strictly to `127.0.0.1` by default and rejects requests carrying non-localhost `Host` headers (preventing DNS rebinding attacks).
2. **No Telemetry & No External Uploads**: `DATAGATE_TELEMETRY_ENABLED` is locked to `false` in Release 1. DataGate never transmits images, annotations, filenames, or metrics to external servers or third-party AI APIs.
3. **Read-Only Dataset Scanning**: Scanning pipelines open dataset files strictly read-only. DataGate never moves, renames, edits, or deletes files inside user dataset directories.

## Filesystem & Image Safety Controls

- **Path Validation & Traversal Prevention**: Every user-supplied dataset directory is checked for null bytes, control characters, UNC network paths (`\\server\share`), drive roots (`C:\`), and system directories (`Windows`, `Program Files`, etc.).
- **Symlink Safety**: Directory traversal (`discover_dataset_files`) uses `os.walk(..., followlinks=False)` and checks ancestor segments (`check_symlink_within_root`) so symlinks escaping the dataset root are skipped and recorded rather than followed.
- **Scoped Image Previews**: `GET /api/scans/{scan_id}/preview` never accepts arbitrary OS file paths; it looks up registered `ScannedImage` entries in SQLite and verifies canonical containment (`is_relative_to(dataset_root)`) before generating a fresh stripped JPEG thumbnail.
- **Decompression Bomb & Resource Guards**: Pillow's `Image.MAX_IMAGE_PIXELS` limit and configurable `max_file_size_mb` prevent oversized or maliciously crafted images from exhausting 16 GB workstation RAM.
- **No Code Execution**: Dataset `.py`, `.sh`, `.bat`, `.exe`, or YAML/JSON files are never executed (`yaml.safe_load` and `json.loads` only).
- **CSV Formula Injection Escaping**: Leading `=`, `+`, `-`, `@`, `\t`, `\r` characters are prefixed in CSV exports.
- **Log Sanitization**: Control characters and newlines are stripped before logging user-controlled paths or error messages.

## Local Request & Cross-Origin Protection

- CORS origins are restricted to configured localhost development/runtime ports (`127.0.0.1:5173`, `localhost:5173`, `127.0.0.1:8420`, `localhost:8420`).
- State-changing requests (`POST`, `PUT`, `DELETE`) require either an ephemeral per-session token (`X-DataGate-Token`, generated dynamically on startup and never hardcoded in source) or an explicit custom non-simple header (`X-DataGate-Request`), blocking cross-site request forgery (CSRF) from third-party browser tabs.

## Known Security Limitations

- Local processes running under the same Windows user account can read the local SQLite database (`datagate_data/datagate.db`) and `.datagate/local_session.token` file; standard OS user account isolation protects single-user workstations, while multi-tenant authentication is deferred to Release 3.
- If a user explicitly starts `datagate serve --host 0.0.0.0`, network exposure protections rely on the user's firewall; DataGate displays an explicit warning when binding outside localhost.
