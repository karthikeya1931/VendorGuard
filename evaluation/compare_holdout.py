"""Approved, metered hybrid comparison. Does not alter production extraction."""

import argparse
import csv
from collections import Counter
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, UTC
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import sqlite3
import statistics
from time import perf_counter
from urllib.error import HTTPError

from evaluation.holdout import EVALUATION_DATE, score_document
from vendorguard import portal
from vendorguard.config import load_local
from vendorguard.database import initialize, connect
from vendorguard.issues import derive, summary
from vendorguard.parser import TYPES
from vendorguard.router import VERSION
from vendorguard.screening import screen
from vendorguard.semantic import Settings, groq
from vendorguard.schemas import Issue
from vendorguard.workflow import run, POLICY_VERSION

INPUT_PRICE, OUTPUT_PRICE = 0.17 / 1_000_000, 0.36 / 1_000_000
ALLOWANCE = 8192 * INPUT_PRICE + 1800 * OUTPUT_PRICE
REASON_MAP = {
    "PAN_GSTIN_MISMATCH": {"PAN_DOCUMENT_MISMATCH", "GSTIN_PAN_DOCUMENT_MISMATCH"},
    "DUPLICATE_BANK_ACCOUNT_ACROSS_VENDORS": {"SHARED_BANK_ACCOUNT"},
    "AMBIGUOUS_BANK_ACCOUNT_NUMBER": {"bank_verification"},
}


class BenchmarkStop(BaseException):
    """Bypass production retry handlers for explicit global budget/config stop."""


class Meter:
    def __init__(self, path, provider=groq):
        self.path, self.provider = path, provider
        self.rows = []
        self.phase, self.vendor = "", ""
        self.attempts = Counter()

    def __call__(self, payload, timeout):
        if len(self.rows) >= 48:
            raise BenchmarkStop("48-request authorization exhausted")
        reservation = sum(
            r["estimated_cost_usd"]
            if r["estimated_cost_usd"] is not None
            else ALLOWANCE
            for r in self.rows
        )
        if reservation + ALLOWANCE > 0.15:
            raise BenchmarkStop("Spend authorization would be exceeded")
        content = json.loads(payload["messages"][1]["content"])
        key = (self.phase, self.vendor, content["type"])
        attempt = self.attempts[key]
        self.attempts[key] += 1
        row = dict(
            phase=self.phase,
            vendor_id=self.vendor,
            document_type=content["type"],
            request_index=len(self.rows) + 1,
            retry_index=attempt,
            requested_fields=content["fields"],
            prompt_tokens=None,
            completion_tokens=None,
            estimated_cost_usd=None,
            status="started",
            usage=None,
        )
        self.rows.append(row)
        start = perf_counter()
        fatal = False
        try:
            response = self.provider(payload, timeout)
            usage = response.get("usage") or {}
            row["usage"] = usage
            if all(
                type(usage.get(k)) is int
                for k in ("prompt_tokens", "completion_tokens")
            ):
                row.update(
                    prompt_tokens=usage["prompt_tokens"],
                    completion_tokens=usage["completion_tokens"],
                )
                row["estimated_cost_usd"] = (
                    usage["prompt_tokens"] * INPUT_PRICE
                    + usage["completion_tokens"] * OUTPUT_PRICE
                )
            row["status"] = "response_received"
            row["finish_reason"] = response.get("choices", [{}])[0].get("finish_reason")
            return response
        except HTTPError as exc:
            row["status"] = "http_" + str(exc.code)
            fatal = exc.code in {400, 401, 403, 404, 422}
            if not fatal:
                raise
        except OSError:
            row["status"] = "transport_failure"
            raise
        finally:
            row["elapsed_ms"] = (perf_counter() - start) * 1000
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(row) + "\n")
            print(
                f"API {row['request_index']}/48 | {self.phase} {self.vendor} {content['type']} | {row['status']} | {row['elapsed_ms']:.0f} ms",
                flush=True,
            )
        if fatal:
            raise BenchmarkStop(
                "Provider configuration/model access failed; no automatic restart"
            )


def percentile95(values):
    return sorted(values)[math.ceil(0.95 * len(values)) - 1] if values else None


def write_csv(path, rows):
    if not rows:
        path.write_text("status\nNOT_RUN\n", encoding="utf-8")
        return
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(
            {
                k: json.dumps(v) if isinstance(v, (list, dict)) else v
                for k, v in row.items()
            }
            for row in rows
        )


def process(identifier, pdfs, contact, meter):
    """Only documents and legitimate contact data enter the production pipeline."""
    start = perf_counter()
    preview = portal.prepare(contact, pdfs, client=meter)
    outcome = run(
        preview["form"],
        preview["files"],
        today=EVALUATION_DATE,
        client=meter,
        submission_id=preview["submission_id"],
        portal_review={
            "preview_token": preview["preview_token"],
            "resume_token": preview["resume_token"],
            "confirmed": True,
        },
    )
    return dict(
        vendor_id=identifier,
        documents=preview["documents"],
        outcome=outcome.model_dump(),
        end_to_end_ms=(perf_counter() - start) * 1000,
    )


def failure_stage(doc, field_scores):
    error = doc.get("error", "").lower()
    if doc.get("failure_type") in {"SCANNED", "INVALID_FILE", "LIMIT", "MISSING"}:
        return "PDF safety/readability"
    if (
        not doc["fields"].get("document_type")
        or doc["fields"]["document_type"] != doc["expected"]
    ):
        return "Document classification"
    if any(f["status"] == "ambiguous" and not f["correct"] for f in field_scores):
        return "Ambiguity detection"
    if "unsupported or conflicting evidence" in error:
        return "Evidence validation"
    if "provider " in error or "call budget" in error:
        return "Technical failure"
    if doc.get("llm_calls") and doc.get("error"):
        return "Semantic extraction"
    if "invalid source value" in error:
        return "Normalization (or malformed candidate; attribution uncertain)"
    if any(not f["correct"] and f["actual"] is not None for f in field_scores):
        return "Field candidate association/spatial extraction (attribution uncertain)"
    if doc.get("error") or any(not f["correct"] for f in field_scores):
        return "Field candidate generation"
    return "PASS"


def mapped_expected_reasons(outcome):
    return set().union(*(REASON_MAP.get(c, {c}) for c in outcome["reason_codes"]))


def expected_action(outcome):
    owner = outcome["resolution_owner"]
    owner = "PROCUREMENT_REVIEWER" if owner == "HUMAN_REVIEWER" else owner
    return dict(
        owner=owner, replacements=sorted(outcome["documents_requiring_replacement"])
    )


def result_tables(name, records, vendors, meter_rows):
    fields, documents, decisions = [], [], []
    approved_v01 = any(
        r["vendor_id"] == "V01" and r["outcome"]["status"] == "APPROVED"
        for r in records
    )
    for record, vendor in zip(records, vendors):
        for expected, doc in zip(
            sorted(vendor["documents"], key=lambda d: TYPES.index(d["document_type"])),
            record["documents"],
        ):
            scored = score_document(expected, doc)
            fields.extend(dict(configuration=name, **f) for f in scored)
            documents.append(
                dict(
                    configuration=name,
                    vendor_id=vendor["vendor_id"],
                    document_id=expected["document_id"],
                    document_type=expected["document_type"],
                    layout=expected["layout_category"],
                    classification_correct=doc["fields"].get("document_type")
                    == expected["document_type"],
                    runtime_complete=not doc["error"]
                    and doc["fields"].get("document_type") == expected["document_type"],
                    scoring_complete=all(f["correct"] for f in scored),
                    correct_fields=sum(f["correct"] for f in scored),
                    field_count=len(scored),
                    failure_stage=failure_stage(doc, scored),
                    error=doc["error"],
                    ambiguity=doc["ambiguity"],
                    method=doc["method"],
                    cache_hit=doc["cache_hit"],
                    llm_calls=doc["llm_calls"],
                    extraction_ms=doc["duration_ms"],
                )
            )
        actual = record["outcome"]
        expectation = vendor["expected_business_outcome"]
        plan = summary(
            [Issue.model_validate(i) for i in actual["issues"]],
            actual["status"],
        )
        owners = sorted(
            {
                i["resolution_owner"]
                for i in actual["issues"]
                if i["resolution_status"] == "OPEN" and i["resolution_owner"] != "NONE"
            }
        )
        expected_plan = expected_action(expectation)
        actual_plan = dict(owners=owners, replacements=plan["documents"])
        action_match = (
            owners
            == ([] if expected_plan["owner"] == "NONE" else [expected_plan["owner"]])
            and plan["documents"] == expected_plan["replacements"]
        )
        signature_match = action_match
        action_match = action_match and mapped_expected_reasons(expectation) <= set(
            actual["reason_codes"]
        )
        if "AMBIGUOUS_BANK_ACCOUNT_NUMBER" in expectation["reason_codes"]:
            bank = next(d for d in record["documents"] if d["expected"] == TYPES[2])
            action_match = (
                action_match
                and bank["fields"].get("account_number") is None
                and "conflict" in bank["ambiguity"].get("account_number", "")
            )
        decisions.append(
            dict(
                configuration=name,
                vendor_id=vendor["vendor_id"],
                expected=expectation["decision"],
                actual=actual["status"],
                status_agreement=actual["status"] == expectation["decision"],
                expected_reason_codes=sorted(mapped_expected_reasons(expectation)),
                actual_reason_codes=sorted(actual["reason_codes"]),
                reason_set_agreement=set(actual["reason_codes"])
                == mapped_expected_reasons(expectation),
                expected_action=expected_plan,
                actual_action=actual_plan,
                action_agreement=action_match,
                action_signature_agreement=signature_match,
                shared_bank_dependency="NOT_DEMONSTRATED"
                if vendor["vendor_id"] == "V09" and not approved_v01
                else "not_applicable"
                if vendor["vendor_id"] != "V09"
                else "prerequisite_approved",
                failed_rules=[
                    r
                    for r in actual["rules"]
                    if r["result"] not in {"PASS", "NOT_APPLICABLE"}
                ],
                elapsed_ms=record["end_to_end_ms"],
            )
        )
    calls = [r for r in meter_rows if r["phase"] == name]
    times = [r["end_to_end_ms"] for r in records]
    metrics = dict(
        configuration=name,
        status="MEASURED",
        documents=len(documents),
        fields=len(fields),
        classification_correct=sum(d["classification_correct"] for d in documents),
        runtime_complete_documents=sum(d["runtime_complete"] for d in documents),
        scoring_complete_documents=sum(d["scoring_complete"] for d in documents),
        present_correct=sum(f["correct"] for f in fields if f["status"] == "present"),
        present_total=sum(f["status"] == "present" for f in fields),
        all_fields_correct=sum(f["correct"] for f in fields),
        ambiguous_correct=sum(
            f["correct"] for f in fields if f["status"] == "ambiguous"
        ),
        ambiguous_total=sum(f["status"] == "ambiguous" for f in fields),
        ambiguity_detection_correct=sum(
            f["status"] == "ambiguous"
            and f["actual"] is None
            and "conflict" in (f["ambiguity"] or "")
            for f in fields
        ),
        conflicting_values_selected=sum(
            f["actual"] is not None for f in fields if f["status"] == "ambiguous"
        ),
        decision_agreement=sum(d["status_agreement"] for d in decisions),
        decision_total=len(decisions),
        reason_set_agreement=sum(d["reason_set_agreement"] for d in decisions),
        action_agreement=sum(d["action_agreement"] for d in decisions),
        false_approvals=sum(
            d["actual"] == "APPROVED" and d["expected"] != "APPROVED" for d in decisions
        ),
        false_pending_vs_dataset=sum(
            d["actual"] == "PENDING" and d["expected"] != "PENDING" for d in decisions
        ),
        false_rejections=sum(
            d["actual"] == "REJECTED" and d["expected"] != "REJECTED" for d in decisions
        ),
        median_vendor_ms=statistics.median(times),
        p95_vendor_ms=percentile95(times),
        llm_calls=len(calls),
        retries=sum(r["retry_index"] > 0 for r in calls),
        input_tokens=sum(r["prompt_tokens"] or 0 for r in calls)
        if all(r["prompt_tokens"] is not None for r in calls)
        else None,
        output_tokens=sum(r["completion_tokens"] or 0 for r in calls)
        if all(r["completion_tokens"] is not None for r in calls)
        else None,
        estimated_api_cost_usd=sum(r["estimated_cost_usd"] or 0 for r in calls)
        if all(r["estimated_cost_usd"] is not None for r in calls)
        else None,
        usage_unavailable_attempts=sum(r["prompt_tokens"] is None for r in calls),
        known_input_tokens_subtotal=sum(r["prompt_tokens"] or 0 for r in calls),
        known_output_tokens_subtotal=sum(r["completion_tokens"] or 0 for r in calls),
        known_usage_cost_subtotal_usd=sum(r["estimated_cost_usd"] or 0 for r in calls),
        action_signature_agreement=sum(
            d["action_signature_agreement"] for d in decisions
        ),
        cache_hits=sum(d["cache_hit"] for d in documents),
        cache_misses=sum(not d["cache_hit"] for d in documents),
    )
    return metrics, documents, fields, decisions


def copy_cache(source, destination):
    initialize(destination)
    with (
        closing(sqlite3.connect(source)) as src,
        closing(sqlite3.connect(destination)) as dest,
        dest,
    ):
        dest.execute(
            "CREATE TABLE IF NOT EXISTS extraction_cache(key TEXT PRIMARY KEY, document TEXT NOT NULL)"
        )
        dest.executemany(
            "INSERT INTO extraction_cache VALUES(?,?)",
            src.execute("SELECT key,document FROM extraction_cache").fetchall(),
        )


def fixture_companions():
    """Only existing PDF paths are read from the regression manifest; no answer values."""
    root = Path("tests/fixtures/vendorguard_test_dataset")
    manifest = json.loads((root / "ground_truth.json").read_text())
    entry = next(c for c in manifest["cases"] if c["case_id"] == "A1")
    return [
        (root / manifest["documents"][k]["path"]).read_bytes()
        for k in entry["document_ids"]
    ]


def controlled_bank_test(path, companion_pdfs, contact):
    # This independent positive control must never make unmetered provider calls.
    os.environ["LLM_ENABLED"] = "false"
    os.environ["DB_PATH"] = str(path)
    preview = portal.prepare(contact, companion_pdfs)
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
    if outcome.status != "APPROVED":
        raise ValueError("Independent companion positive control did not approve")
    from vendorguard.validators import normalize

    form = {k: normalize(k, v) for k, v in preview["form"].items()}
    form.update(
        legal_name="independent treasury component test private limited",
        pan="ABCCD1234X",
        gstin="36ABCCD1234X1ZA",
    )
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        checks = screen(db, form, "independent-component", [])
        risk = next(r for r in checks if r.rule_id == "SHARED_BANK_ACCOUNT")
        actionable = derive("component", [risk], {})
    return dict(
        scope="SEPARATE_COMPONENT_TEST_NOT_V09",
        positive_control=outcome.status,
        shared_bank_result=risk.model_dump(),
        actions=[i.model_dump() for i in actionable],
    )


def run_comparison(root, baseline_path, output):
    if output.exists():
        raise ValueError("Use a new output directory; no automatic live rerun")
    ground = json.loads((root / "ground_truth.json").read_text())
    baseline = json.loads(baseline_path.read_text())
    if (
        baseline["ground_truth_sha256"]
        != hashlib.sha256((root / "ground_truth.json").read_bytes()).hexdigest()
    ):
        raise ValueError("Baseline ground-truth fingerprint differs")
    vendors = sorted(ground["vendors"], key=lambda v: v["processing_order"])
    for d in [d for v in vendors for d in v["documents"]] + ground[
        "robustness_challenges"
    ]:
        path = (root / d["path"]).resolve()
        if (
            not path.is_relative_to(root.resolve())
            or hashlib.sha256(path.read_bytes()).hexdigest() != d["sha256"]
        ):
            raise ValueError("Holdout path or PDF fingerprint mismatch")
    load_local()
    cfg = Settings()
    if (
        cfg.model != "openai/gpt-oss-20b"
        or not os.getenv("LLM_API_KEY")
        or cfg.provider != "groq"
    ):
        raise ValueError("Approved Groq model/credentials required; no substitution")
    os.environ.update(
        LLM_ENABLED="true", EMAIL_ENABLED="false", LLM_MAX_CALLS="3", TAX_ANCHOR="gst"
    )
    cfg = Settings()
    if (cfg.chars, cfg.tokens, cfg.retries, cfg.timeout) != (8000, 1800, 1, 12):
        raise ValueError("Settings differ from approved preflight")
    output.mkdir(parents=True)
    meter = Meter(output / "api_attempts.jsonl")
    state = dict(
        model=cfg.model,
        settings=asdict(cfg),
        policy=POLICY_VERSION,
        extraction=VERSION,
        reference_date=str(EVALUATION_DATE),
        python=platform.python_version(),
        platform=platform.platform(),
        baseline_sha256=hashlib.sha256(baseline_path.read_bytes()).hexdigest(),
        phases={},
        robustness=[],
        controlled_screening=None,
    )
    (output / "run_state.json").write_text(json.dumps(state, indent=2))
    try:
        for phase in ("hybrid_cold", "hybrid_warm"):
            path = output / (phase + ".db")
            if phase == "hybrid_warm":
                copy_cache(output / "hybrid_cold.db", path)
            os.environ["DB_PATH"] = str(path)
            meter.phase = phase
            state["phases"][phase] = []
            for vendor in vendors:
                meter.vendor = vendor["vendor_id"]
                c = vendor["contact"]
                contact = {
                    k: c[k]
                    for k in ("contact_person", "email", "correspondence_address")
                }
                contact.update(
                    phone_number=c["mobile"], product_category=c["business_category"]
                )
                by_type = {
                    d["document_type"]: (root / d["path"]).read_bytes()
                    for d in vendor["documents"]
                }
                record = process(
                    vendor["vendor_id"], [by_type[k] for k in TYPES], contact, meter
                )
                state["phases"][phase].append(record)
                (output / "run_state.json").write_text(json.dumps(state, indent=2))
                print(
                    f"{phase} {vendor['vendor_id']}: {record['outcome']['status']}",
                    flush=True,
                )
        companions = fixture_companions()
        contact = dict(
            contact_person="Synthetic benchmark contact",
            email="benchmark@synthetic.example",
            phone_number="9000000001",
            product_category="Synthetic test services",
            correspondence_address="",
        )
        state["controlled_screening"] = controlled_bank_test(
            output / "controlled_bank.db", companions, contact
        )
        os.environ["LLM_ENABLED"] = "true"
        for challenge in ground["robustness_challenges"]:
            meter.phase, meter.vendor = "robustness", challenge["document_id"]
            slot = (
                challenge["actual_document_type"]
                if challenge["actual_document_type"] in TYPES
                else TYPES[2]
            )
            pdfs = list(companions)
            pdfs[TYPES.index(slot)] = (root / challenge["path"]).read_bytes()
            os.environ["DB_PATH"] = str(output / (challenge["document_id"] + ".db"))
            record = process(challenge["document_id"], pdfs, contact, meter)
            record["upload_slot"] = slot
            state["robustness"].append(record)
            (output / "run_state.json").write_text(json.dumps(state, indent=2))
    except BenchmarkStop as exc:
        state["stopped"] = str(exc)
        print(str(exc), flush=True)
    finally:
        state["api_attempts"] = meter.rows
        (output / "run_state.json").write_text(json.dumps(state, indent=2))
    if state.get("stopped"):
        return state
    export(output, baseline, ground, state)
    return state


def export(output, baseline, ground, state):
    vendors = sorted(ground["vendors"], key=lambda v: v["processing_order"])
    summaries, docs, fields, decisions = [], [], [], []
    configs = {"deterministic_only": baseline["records"], **state["phases"]}
    for name, records in configs.items():
        m, d, f, v = result_tables(name, records, vendors, state["api_attempts"])
        summaries.append(m)
        docs.extend(d)
        fields.extend(f)
        decisions.extend(v)
    summaries.insert(
        1, dict(configuration="LLM_only", status="NOT_RUN_UNDEFINED_NOT_AUTHORIZED")
    )
    robust = []
    for record in state["robustness"]:
        outcome = record["outcome"]
        doc = next(
            d for d in record["documents"] if d["expected"] == record["upload_slot"]
        )
        identifier = record["vendor_id"]
        risk = (
            identifier == "R-conflicting_pan" and doc["fields"].get("pan") is not None
        )
        robust.append(
            dict(
                document_id=identifier,
                status=outcome["status"],
                false_approval=outcome["status"] == "APPROVED",
                selected_conflicting_pan=risk,
                document_type=doc["fields"].get("document_type"),
                fields=doc["fields"],
                ambiguity=doc["ambiguity"],
                failure_type=doc["failure_type"],
                error=doc["error"],
                llm_calls=doc["llm_calls"],
                issues=[
                    i
                    for i in outcome["issues"]
                    if i["rule_code"] in {record["upload_slot"], "GSTIN"}
                ],
                target_rules=[
                    r
                    for r in outcome["rules"]
                    if r["rule_id"] in {record["upload_slot"], "GSTIN"}
                ],
                elapsed_ms=record["end_to_end_ms"],
            )
        )
    for filename, rows in [
        ("benchmark_summary.csv", summaries),
        ("document_results.csv", docs),
        ("field_results.csv", fields),
        ("vendor_decision_results.csv", decisions),
        ("robustness_results.csv", robust),
    ]:
        write_csv(output / filename, rows)
    (output / "summary.json").write_text(
        json.dumps(dict(summary=summaries, robustness=robust), indent=2)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approved-live", action="store_true")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("benchmark_results")
        / ("hybrid-live-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")),
    )
    args = parser.parse_args()
    if not args.approved_live:
        parser.error(
            "Explicit approved-live flag required; never starts paid calls implicitly"
        )
    run_comparison(
        Path("benchmarks/vendorguard_holdout_dataset"),
        Path("benchmark_results/holdout-offline-20261228/results.json"),
        args.output,
    )


if __name__ == "__main__":
    main()
