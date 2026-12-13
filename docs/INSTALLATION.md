# DataGate Installation & Setup Guide (Windows 11)

## System Requirements

- **OS**: Windows 11 (also compatible with macOS and Linux)
- **Hardware**: Standard CPU (tested on Intel Core i5-12500H, 16 GB RAM). **No GPU required.**
- **Python**: Python 3.11+ (verified on Python 3.14.2)
- **Node.js**: Node.js 20+ (verified on Node v22.12.0, npm 11.8.0)

## 1. Python Backend & CLI Setup

Open PowerShell inside the repository root (`d:\DataGate`):

```powershell
# Create a dedicated virtual environment
python -m venv .venv

# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Upgrade pip and install backend + dev tools + CLI in editable mode
python -m pip install --upgrade pip
pip install -e .\backend[dev] -e .\cli
```

Verify installation:

```powershell
datagate version
datagate doctor
```

## 2. React Frontend Setup

```powershell
cd apps\web
npm install
npm run build
cd ..\..
```

## 3. Environment Configuration

Copy `.env.example` to `.env` only if you want to override defaults:

```powershell
Copy-Item .env.example .env
```

Key environment variables:
- `DATAGATE_HOST` (default `127.0.0.1`)
- `DATAGATE_PORT` (default `8420`)
- `DATAGATE_DB_PATH` (default `./datagate_data/datagate.db`)
- `DATAGATE_REPORTS_DIR` (default `./reports`)
- `DATAGATE_LOCAL_AUTH_ENABLED` (default `true`)
- `DATAGATE_DEFAULT_WORKERS` (default `4`)
- `DATAGATE_MAX_IMAGE_PIXELS` (default `89478485`)
- `DATAGATE_MAX_FILE_SIZE_MB` (default `50`)
- `DATAGATE_TELEMETRY_ENABLED` (default `false`)

## 4. Running Frontend and Backend

### Single-Command Local Mode (Recommended)
Once `apps\web\dist` is built (`npm run build`), run:

```powershell
.\.venv\Scripts\datagate.exe serve --open-browser
```

### Development Mode (Hot Reload)
Run `.\scripts\run-dev.ps1` or open two PowerShell windows:

**Window 1 (FastAPI Backend):**
```powershell
.\.venv\Scripts\Activate.ps1
uvicorn datagate.api.app:app --host 127.0.0.1 --port 8420 --reload
```

**Window 2 (Vite React Dev Server):**
```powershell
cd apps\web
npm run dev
```

Access the app at `http://127.0.0.1:5173`.

## Troubleshooting

- **PowerShell Execution Policy blocks `Activate.ps1`**:
  Run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` or invoke `.\.venv\Scripts\python.exe` directly.
- **Access Denied inside workspace directory**:
  Ensure your Windows account has Modify permissions on the project folder.
- **Native folder dialog does not appear**:
  In headless sessions or remote shells without desktop UI access, paste the full local directory path into the input box and click **Inspect**.
- **Local HTTP client reports `Direct IP access is not allowed`**:
  On Windows workstations with an active system or corporate HTTP proxy, ensure localhost bypasses the proxy (`$env:NO_PROXY="127.0.0.1,localhost"`).
