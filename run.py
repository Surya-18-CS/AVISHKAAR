"""Unified single-command launcher for PharmaLead AI (merged Backend + Frontend)."""
from pathlib import Path
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
VENV_PYTHON = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"


def main():
    # If npm is installed and frontend/dist doesn't exist yet, build Vite React bundle
    npm_path = shutil.which("npm")
    dist_index = FRONTEND_DIR / "dist" / "index.html"
    if npm_path and not dist_index.exists():
        print("[PharmaLead AI] Building React + Vite frontend bundle into frontend/dist...")
        if not (FRONTEND_DIR / "node_modules").exists():
            subprocess.run([npm_path, "install"], cwd=str(FRONTEND_DIR), check=False)
        subprocess.run([npm_path, "run", "build"], cwd=str(FRONTEND_DIR), check=False)

    py_exe = str(VENV_PYTHON) if VENV_PYTHON.exists() else sys.executable
    port = os.environ.get("PHARMALEAD_PORT", "8000")
    if not port.isdigit() or not 1 <= int(port) <= 65535:
        raise ValueError("PHARMALEAD_PORT must be a valid TCP port number")
    print(f"[PharmaLead AI] Starting unified server at http://127.0.0.1:{port} (API Docs: /docs)")
    subprocess.run(
        [py_exe, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", port],
        cwd=str(BACKEND_DIR),
        check=True,
    )


if __name__ == "__main__":
    main()
