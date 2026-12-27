"""Explicit synthetic acceptance CLI. Only --live enables provider calls."""

import argparse
import json
import os
from contextlib import closing
from datetime import date
from pathlib import Path
from uuid import uuid4
from vendorguard.config import load_local
from vendorguard.database import connect, add_prohibited
from vendorguard.workflow import run
from vendorguard.semantic import Settings


def evaluate(path: Path) -> dict:
    root = (
        Path(__file__).resolve().parents[1] / "tests/fixtures/vendorguard_test_dataset"
    )
    manifest = json.loads((root / "ground_truth.json").read_text())
    cases = {case["case_id"]: case for case in manifest["cases"]}
    os.environ["DB_PATH"] = str(path)
    results = {}
    report = {
        "synthetic_only": True,
        "mode": "live Groq",
        "policy": "decision-3.0",
        "runs": [],
    }
    for key in manifest["execution_order"]:
        case = cases[key]
        pdfs = [
            (root / manifest["documents"][doc]["path"]).read_bytes()
            for doc in case["document_ids"]
        ]
        options = {"submission_id": "evaluation-" + key, "today": date(2026, 12, 27)}
        if case["previous_case_id"]:
            previous = results[case["previous_case_id"]]
            options.update(
                application_id=previous.application_id, parent_version=previous.version
            )
            pdfs = [None, pdfs[1], None]
        outcome = run(case["form_input"], pdfs, **options)
        results[key] = outcome
        with closing(connect(path)) as db:
            docs = json.loads(
                db.execute(
                    "SELECT snapshot FROM runs WHERE run_id=?", (outcome.run_id,)
                ).fetchone()[0]
            )["documents"]
            masters = db.execute("SELECT count(*) FROM vendor_master").fetchone()[0]
        item = {
            "case": key,
            "application_id": outcome.application_id,
            "version": outcome.version,
            "status": outcome.status,
            "review_type": outcome.review_type,
            "reason_codes": outcome.reason_codes,
            "methods": [d["method"] for d in docs],
            "cache_hits": [d["cache_hit"] for d in docs],
            "llm_calls": sum(d["llm_calls"] for d in docs),
            "master_count": masters,
        }
        report["runs"].append(item)
        print(json.dumps(item))
        if outcome.status != case["expected_decision"] or not set(
            case["expected_reason_codes"]
        ) <= set(outcome.reason_codes):
            report["passed"] = False
            return report
    assert results["C1"].application_id == results["C2"].application_id
    assert results["D1"].review_type == "HIGH_RISK_MANUAL_REVIEW"
    assert report["runs"][-1]["master_count"] == 3
    assert report["runs"][3]["cache_hits"] == [True, False, True]
    form = cases["A1"]["form_input"]
    add_prohibited(path, form["legal_name"], form["pan"], form["gstin"])
    rejected = run(
        form,
        [
            (root / manifest["documents"][doc]["path"]).read_bytes()
            for doc in cases["A1"]["document_ids"]
        ],
        today=date(2026, 12, 27),
        submission_id="fictional-rejection",
    )
    assert rejected.status == "REJECTED"
    with closing(connect(path)) as db:
        report["counts"] = {
            table: db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            for table in (
                "applications",
                "application_versions",
                "runs",
                "vendor_master",
                "notifications",
                "submissions",
                "version_documents",
            )
        }
    report["rejection"] = {"status": rejected.status, "codes": rejected.reason_codes}
    report["passed"] = True
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", action="store_true", help="Send synthetic B1 bank text to Groq"
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=Path("data") / ("m3-evaluation-" + uuid4().hex + ".db"),
    )
    parser.add_argument("--report", type=Path, default=Path("docs/m3_live_result.json"))
    args = parser.parse_args()
    if not args.live:
        parser.error(
            "Use --live explicitly; normal pytest uses injected test responses"
        )
    if args.db.exists():
        parser.error("Use a fresh database path; existing records are never reset")
    load_local()
    os.environ["LLM_ENABLED"] = "true"
    os.environ["LLM_MAX_RETRIES"] = "0"
    os.environ["LLM_MAX_CALLS"] = "1"
    cfg = Settings()
    if not os.getenv("LLM_API_KEY") or cfg.provider != "groq" or not cfg.model:
        parser.error("Configure a Groq API key, provider and model locally")
    report = evaluate(args.db)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2))
    if not report["passed"]:
        raise SystemExit(
            "Acceptance failed; review the report (no automatic live retry)"
        )
    print("PASS: ordered five-case sequence and separate fictional rejection")


if __name__ == "__main__":
    main()
