"""Explicit synthetic prohibited-registry setup; never writes approvals."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument(
        "--enable-fictional-exclusion", action="store_true", required=True
    )
    args = parser.parse_args()
    if not args.db.exists():
        raise ValueError("Start a clean demo and approve A1 first")
    from vendorguard.database import add_prohibited

    g = json.loads(
        (ROOT / "tests/fixtures/vendorguard_test_dataset/ground_truth.json").read_text()
    )
    f = next(c["form_input"] for c in g["cases"] if c["case_id"] == "A1")
    add_prohibited(args.db, f["legal_name"], f["pan"], f["gstin"])
    print(
        "Fictional demo exclusion enabled. No approvals or prior decisions were changed."
    )


if __name__ == "__main__":
    main()
