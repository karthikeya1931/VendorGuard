"""Offline workflow verification. MOCKED AI, never presented as live inference."""

import json
import os
import sqlite3
import sys
from pathlib import Path
from datetime import date

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from tests.test_m2 import controlled
    from vendorguard.workflow import run
    from vendorguard.database import add_prohibited
    from vendorguard.reporting import dashboard

    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db", type=Path, default=ROOT / "data/offline-release-verification.db"
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=ROOT / "data/offline-release-verification-result.json",
    )
    args = parser.parse_args()
    path = args.db.resolve()
    if path.exists():
        raise ValueError(
            "Use a fresh verification DB; rename the prior file rather than overwrite it"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    os.environ.update(
        DB_PATH=str(path),
        LLM_ENABLED="false",
        EMAIL_ENABLED="false",
        GROQ_API_KEY="",
        LLM_API_KEY="",
    )
    fixture = ROOT / "tests/fixtures/vendorguard_test_dataset"
    g = json.loads((fixture / "ground_truth.json").read_text())
    cases = {c["case_id"]: c for c in g["cases"]}
    results = {}
    report = dict(mode="OFFLINE_MOCKED_AI_NOT_LIVE", database=str(path), runs=[])
    for key in g["execution_order"]:
        c = cases[key]
        pdfs = [
            (fixture / g["documents"][d]["path"]).read_bytes()
            for d in c["document_ids"]
        ]
        options = {}
        if key == "C2":
            options = dict(
                application_id=results["C1"].application_id, parent_version=1
            )
            pdfs = [None, pdfs[1], None]
        result = run(
            c["form_input"],
            pdfs,
            today=date(2026, 12, 28),
            client=controlled,
            submission_id="release-" + key,
            **options,
        )
        results[key] = result
        assert result.status == c["expected_decision"]
        report["runs"].append(
            dict(
                case=key,
                application_id=result.application_id,
                version=result.version,
                status=result.status,
                reason_codes=result.reason_codes,
            )
        )
    c = cases["A1"]
    add_prohibited(
        path,
        c["form_input"]["legal_name"],
        c["form_input"]["pan"],
        c["form_input"]["gstin"],
    )
    rejection = run(
        c["form_input"],
        [(fixture / g["documents"][d]["path"]).read_bytes() for d in c["document_ids"]],
        today=date(2026, 12, 28),
        client=controlled,
        submission_id="release-fictional-policy",
    )
    assert rejection.status == "REJECTED"
    assert results["C1"].application_id == results["C2"].application_id
    with sqlite3.connect(path) as db:
        report["counts"] = {
            t: db.execute("SELECT count(*) FROM " + t).fetchone()[0]
            for t in [
                "runs",
                "applications",
                "application_versions",
                "notifications",
                "vendor_master",
            ]
        }
        report["evidence_snapshots"] = db.execute(
            "select count(*) from runs where snapshot is not null"
        ).fetchone()[0]
    assert (
        report["counts"]["vendor_master"] == 3
        and report["counts"]["notifications"] == 6
    )
    report["rejection"] = rejection.status
    os.environ["PROCUREMENT_ACCESS_CODE"] = "offline-verification-only"
    data = dashboard("offline-verification-only")
    report["dashboard"] = {
        k: data[k]
        for k in [
            "total",
            "counts",
            "approval_rate",
            "high_risk",
            "llm_calls",
            "cache_hits",
        ]
    }
    report["actual_paid_api_calls"] = 0
    assert data["total"] == 5 and data["counts"] == {
        "APPROVED": 3,
        "PENDING": 1,
        "REJECTED": 1,
    }
    assert data["high_risk"] == 1
    target = args.report.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
