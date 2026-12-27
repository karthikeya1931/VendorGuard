"""Load local configuration only at explicit app or demo entry points."""

import os
from pathlib import Path
from dotenv import load_dotenv


def load_local(path: Path = Path(__file__).resolve().parents[1] / ".env") -> bool:
    load_dotenv(path, override=False, encoding="utf-8-sig", interpolate=False)
    key = os.getenv("LLM_API_KEY") or os.getenv("GROQ_API_KEY", "")
    if key.strip():
        os.environ["LLM_API_KEY"] = key.strip()
    os.environ.setdefault("LLM_MODEL", "openai/gpt-oss-20b")
    return bool(key.strip())
