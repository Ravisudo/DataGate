# Contributing to DataGate

Thank you for helping improve DataGate. Please keep all contributions aligned with DataGate's core principles:

1. **Local-First & Read-Only**: Scanning operations must never modify, rename, move, or upload original user dataset files.
2. **CPU-Friendly**: Core detectors must run reliably on standard CPU hardware without requiring a GPU.
3. **Honest Evidence**: Distinguish deterministic defects from heuristic signals (`HEURISTIC` / `REVIEW_RECOMMENDED`).

## Local Development Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .\backend[dev] -e .\cli

cd apps\web
npm install
cd ..\..
```

## Running Tests Before Opening a PR

```powershell
.\scripts\run-tests.ps1
cd apps\web
npm run build
```

## Adding a New Detector or Format Parser

- Format parsers: implement `DatasetFormatParser` in `backend/datagate/parsers/` and register it in `backend/datagate/parsers/registry.py`.
- Detectors: subclass `BaseDetector` in `backend/datagate/detectors/`, return standardized `DetectorFinding` records, and add it to `ALL_DETECTORS` in `backend/datagate/detectors/__init__.py`.
