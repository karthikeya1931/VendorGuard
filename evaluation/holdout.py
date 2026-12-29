"""Offline-only holdout evaluation. Expected answers never enter runtime calls."""

import argparse
from collections import Counter
from contextlib import closing
from datetime import date, datetime, UTC
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
from time import perf_counter
import statistics

from vendorguard import portal
from vendorguard.database import connect
from vendorguard.parser import TYPES, canonical
from vendorguard.router import route, VERSION, configuration
from vendorguard.semantic import Settings
from vendorguard.workflow import run, POLICY_VERSION

FIELD_MAP = {
    "validity_start_date": "valid_from",
    "validity_end_date": "valid_to",
    "certificate_issue_date": "issue_date",
}
EVALUATION_DATE = date(2026, 12, 28)


def compare_value(key, value):
    """Evaluator-only conventions, fixed before seeing extraction results."""
    if value is None:
        return None
    value = " ".join(str(value).casefold().split())
    if key in {"constitution_of_business", "registration_type", "account_type"}:
        value = value.replace("_", " ")
    if key in {"legal_name", "registered_address"}:
        value = " ".join(re.findall(r"\w+", value))
    if key == "legal_name":
        value = " ".join(
            {"pvt": "private", "ltd": "limited"}.get(w, w) for w in value.split()
        )
    return value


def score_document(expected, actual):
    rows = []
    for key, truth in expected["fields"].items():
        mapped = (
            "account_holder_name"
            if key == "legal_name" and expected["document_type"] == TYPES[2]
            else FIELD_MAP.get(key, key)
        )
        value = actual["fields"].get(mapped)
        target = truth.get("canonical_value")
        match = (
            value is None
            if truth["status"] == "ambiguous"
            else compare_value(key, value) == compare_value(key, target)
        )
        quote = actual["quotes"].get(mapped, "")
        raw = actual["raw_values"].get(mapped)
        evidence = bool(
            value is not None
            and raw
            and quote
            and actual["pages"].get(mapped, 0) > 0
            and " ".join(raw.split()) in " ".join(quote.split())
        )
        if evidence:
            try:
                evidence = canonical(mapped, raw) == value
            except ValueError:
                evidence = False
        rows.append(
            dict(
                document_id=expected["document_id"],
                field=key,
                runtime_field=mapped,
                status=truth["status"],
                expected=target,
                actual=value,
                correct=match,
                strict_equal=value == target,
                evidence_contract_valid=evidence if value is not None else None,
                ambiguity=actual["ambiguity"].get(mapped),
                strategy=actual["strategies"].get(mapped),
            )
        )
    return rows


def process_inputs(inputs, db_path):
    """No ground truth, expected fields or expected outcomes accepted here."""
    os.environ["DB_PATH"] = str(db_path)
    records = []
    for identifier, contact, pdfs in inputs:
        start = perf_counter()
        preview = portal.prepare(contact, pdfs)
        extracted_ms = (perf_counter() - start) * 1000
        outcome = run(
            preview["form"],
            preview["files"],
            today=EVALUATION_DATE,
            submission_id=preview["submission_id"],
            portal_review={
                "preview_token": preview["preview_token"],
                "resume_token": preview["resume_token"],
                "confirmed": True,
            },
        )
        records.append(
            dict(
                vendor_id=identifier,
                outcome=outcome.model_dump(),
                documents=preview["documents"],
                extraction_ms=extracted_ms,
                end_to_end_ms=(perf_counter() - start) * 1000,
            )
        )
    return records


def no_network(*args, **kwargs):
    raise RuntimeError("Network is disabled for the offline benchmark")


def evaluate(root, output):
    if output.exists():
        raise ValueError(
            "Use a fresh output directory; previous results are never overwritten"
        )
    ground = json.loads((root / "ground_truth.json").read_text(encoding="utf-8"))
    vendors = sorted(ground["vendors"], key=lambda v: v["processing_order"])
    all_docs = [d for v in vendors for d in v["documents"]] + ground[
        "robustness_challenges"
    ]
    for doc in all_docs:
        path = (root / doc["path"]).resolve()
        if (
            not path.is_relative_to(root.resolve())
            or hashlib.sha256(path.read_bytes()).hexdigest() != doc["sha256"]
        ):
            raise ValueError("Dataset path or fingerprint verification failed")
    output.mkdir(parents=True)
    # Never load .env; force offline and prohibit email dispatch regardless of shell settings.
    os.environ.update(
        LLM_ENABLED="false", LLM_MAX_CALLS="0", EMAIL_ENABLED="false", TAX_ANCHOR="gst"
    )
    cfg = Settings(enabled=False)
    db_path = output / "isolated.db"
    inputs = []
    for vendor in vendors:
        c = vendor["contact"]
        contact = {
            k: c[k] for k in ("contact_person", "email", "correspondence_address")
        }
        contact.update(
            phone_number=c["mobile"], product_category=c["business_category"]
        )
        by_type = {
            d["document_type"]: (root / d["path"]).read_bytes()
            for d in vendor["documents"]
        }
        inputs.append((vendor["vendor_id"], contact, [by_type[k] for k in TYPES]))
    old_connect = socket.socket.connect
    socket.socket.connect = no_network
    try:
        records = process_inputs(inputs, db_path)
        warm = []
        for vendor in vendors:
            for d in vendor["documents"]:
                start = perf_counter()
                result = route(
                    (root / d["path"]).read_bytes(),
                    d["document_type"],
                    db_path,
                    cfg,
                    None,
                    [0],
                )
                warm.append(
                    dict(
                        document_id=d["document_id"],
                        cache_hit=result.cache_hit,
                        llm_calls=result.llm_calls,
                        elapsed_ms=(perf_counter() - start) * 1000,
                    )
                )
        challenges = []
        for d in ground["robustness_challenges"]:
            # Upload slots are input setup, not oracle answers supplied to extraction.
            slot = (
                d["actual_document_type"]
                if d["actual_document_type"] in TYPES
                else TYPES[2]
            )
            start = perf_counter()
            result = route(
                (root / d["path"]).read_bytes(), slot, db_path, cfg, None, [0]
            )
            challenges.append(
                dict(
                    document_id=d["document_id"],
                    upload_slot=slot,
                    expected_handling=d["expected_handling"],
                    document=result.model_dump(),
                    elapsed_ms=(perf_counter() - start) * 1000,
                )
            )
    finally:
        socket.socket.connect = old_connect
    fields = []
    decisions = []
    for vendor, record in zip(vendors, records):
        for doc, actual in zip(
            sorted(vendor["documents"], key=lambda d: TYPES.index(d["document_type"])),
            record["documents"],
        ):
            fields.extend(score_document(doc, actual))
        outcome = record["outcome"]
        decisions.append(
            dict(
                vendor_id=vendor["vendor_id"],
                expected=vendor["expected_business_outcome"]["decision"],
                actual=outcome["status"],
                status_match=outcome["status"]
                == vendor["expected_business_outcome"]["decision"],
                actual_reason_codes=outcome["reason_codes"],
                failed_controls=[
                    dict(
                        rule_id=r["rule_id"],
                        result=r["result"],
                        explanation=r["explanation"],
                    )
                    for r in outcome["rules"]
                    if r["result"] not in {"PASS", "NOT_APPLICABLE"}
                ],
            )
        )
    with closing(connect(db_path)) as db:
        counts = {
            table: db.execute("SELECT count(*) FROM " + table).fetchone()[0]
            for table in (
                "applications",
                "application_versions",
                "runs",
                "vendor_master",
                "notifications",
            )
        }
    report = dict(
        mode="deterministic only; no external network",
        evaluation_date=str(EVALUATION_DATE),
        git_commit=subprocess.check_output(
            [
                "git",
                "-c",
                "safe.directory=" + str(Path.cwd()).replace("\\", "/"),
                "rev-parse",
                "HEAD",
            ],
            text=True,
        ).strip(),
        extraction_version=VERSION,
        policy_version=POLICY_VERSION,
        extraction_config=configuration(cfg),
        ground_truth_sha256=hashlib.sha256(
            (root / "ground_truth.json").read_bytes()
        ).hexdigest(),
        normalization="Evaluator-only case/space, enum underscores, name suffixes and address punctuation; strict equality also recorded",
        field_count=len(fields),
        correct_fields=sum(f["correct"] for f in fields),
        present_correct=sum(f["correct"] for f in fields if f["status"] == "present"),
        present_count=sum(f["status"] == "present" for f in fields),
        correct_by_status=dict(Counter(f["status"] for f in fields if f["correct"])),
        status_matches=sum(d["status_match"] for d in decisions),
        llm_calls=sum(d.get("llm_calls", 0) for r in records for d in r["documents"])
        + sum(w["llm_calls"] for w in warm)
        + sum(c["document"]["llm_calls"] for c in challenges),
        warm_hits=sum(w["cache_hit"] for w in warm),
        database_counts=counts,
        median_vendor_ms=statistics.median(r["end_to_end_ms"] for r in records),
        records=records,
        field_scores=fields,
        decisions=decisions,
        warm_extraction=warm,
        challenges=challenges,
    )
    (output / "results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset", type=Path, default=Path("benchmarks/vendorguard_holdout_dataset")
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("benchmark_results")
        / ("holdout-offline-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")),
    )
    args = parser.parse_args()
    report = evaluate(args.dataset, args.output)
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "field_count",
                    "correct_fields",
                    "present_correct",
                    "present_count",
                    "status_matches",
                    "llm_calls",
                    "warm_hits",
                    "database_counts",
                    "median_vendor_ms",
                )
            },
            indent=2,
        )
    )
    print("Report: " + str(args.output / "results.json"))


if __name__ == "__main__":
    main()
