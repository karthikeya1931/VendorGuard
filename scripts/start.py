"""Portable Streamlit launcher: no inference or email at startup."""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from vendorguard.config import load_local
    from vendorguard.database import initialize

    load_local()
    port = int(os.getenv("PORT", "8501"))
    if not 1 <= port <= 65535:
        raise ValueError("PORT must be between 1 and 65535")
    path = Path(os.getenv("DB_PATH", "data/vendor.db")).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    initialize(path)
    if not os.getenv("PROCUREMENT_ACCESS_CODE"):
        print(
            "Procurement access is disabled until PROCUREMENT_ACCESS_CODE is configured.",
            flush=True,
        )
    args = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(ROOT / "app.py"),
        "--server.address",
        "0.0.0.0",
        "--server.port",
        str(port),
        "--server.headless",
        "true",
        "--server.maxUploadSize",
        "5",
        "--browser.gatherUsageStats",
        "false",
    ]
    os.chdir(ROOT)
    if os.name == "nt":
        import subprocess

        raise SystemExit(subprocess.call(args))
    os.execv(sys.executable, args)


if __name__ == "__main__":
    main()
