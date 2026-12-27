"""Confined developer-provided sample sources, never expected answers."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/vendorguard_test_dataset"


def options() -> list[dict]:
    path = ROOT / "demo_inputs.json"
    return json.loads(path.read_text()) if path.exists() else []


def documents(sample: dict) -> list[bytes]:
    result = []
    for item in sample["documents"]:
        path = (FIXTURES / item).resolve()
        if not path.is_relative_to(FIXTURES.resolve()) or path.suffix.lower() != ".pdf":
            raise ValueError("Invalid sample path")
        result.append(path.read_bytes())
    if len(result) != 3:
        raise ValueError("Invalid sample source")
    return result
