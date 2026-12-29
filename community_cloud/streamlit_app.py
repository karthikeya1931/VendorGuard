"""Community Cloud entry point. Deliberately no live inference or SMTP."""

from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vendorguard.public_demo import guard  # noqa: E402

guard()
runpy.run_path(str(ROOT / "app.py"), run_name="__main__")
