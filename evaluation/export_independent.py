"""Post-run only scoring of frozen development evaluation."""

import csv
import json
import math
import statistics
from pathlib import Path
from vendorguard.schemas import Document
from vendorguard.parser import required
from evaluation.release_evaluation import score_field
from evaluation.holdout import FIELD_MAP

OUT = Path("benchmark_results/independent-holdout-decision-5-0")


def write(name, rows):
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with (OUT / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(
            {
                k: json.dumps(v) if isinstance(v, (dict, list)) else v
                for k, v in row.items()
            }
            for row in rows
        )


def percentile(values):
    return sorted(values)[max(0, math.ceil(0.95 * len(values)) - 1)] if values else None


def main():
    state = json.loads((OUT / "state.json").read_text())
    ledger = json.loads((OUT / "persistent_ledger.json").read_text())
    truth = json.loads((OUT / "evaluation_annotations.json").read_text())
    oracle = {v["vendor_id"]: v for v in truth["vendors"]}
    mapping = json.loads((OUT / "reason_action_expectations.json").read_text())
    summaries = []
    documents = []
    fields = []
    decisions = []
    robust = []
    for phase, records in state["phases"].items():
        ds = []
        fs = []
        vs = []
        for record in records:
            vid = record["vendor_id"]
            expected = oracle[vid]
            outcome = record["outcome"]
            issues = outcome["issues"]
            budget = any(
                b["reason"]
                in {"PHASE_ATTEMPT_BUDGET", "SPEND_BUDGET", "DOCUMENT_ATTEMPT_BUDGET"}
                for b in record["guard_blocks"]
            )
            for spec, raw in zip(
                expected["documents"], record["snapshot"]["documents"]
            ):
                # Documents in ground truth may not be stored in slot order.
                raw = next(
                    d
                    for d in record["snapshot"]["documents"]
                    if d["expected"] == spec["document_type"]
                )
                doc = Document.model_validate(
                    {k: v for k, v in raw.items() if k in Document.model_fields}
                )
                rows = []
                for key, annotation in spec["fields"].items():
                    runtime = (
                        "account_holder_name"
                        if key == "legal_name"
                        and spec["document_type"] == "bank_verification"
                        else FIELD_MAP.get(key, key)
                    )
                    score = score_field(runtime, annotation, doc)
                    if annotation["status"] == "ambiguous":
                        score["ambiguity_detected"] = (
                            doc.fields.get(runtime) is None
                            and doc.ambiguity.get(runtime) == "conflicting candidates"
                        )
                    row = dict(
                        configuration=phase,
                        vendor_id=vid,
                        document_id=spec["document_id"],
                        field=key,
                        runtime_field=runtime,
                        source_quote=doc.quotes.get(runtime),
                        source_page=doc.pages.get(runtime),
                        ambiguity_reason=doc.ambiguity.get(runtime),
                        strategy=doc.strategies.get(runtime),
                        rejected_claims=[
                            r for r in doc.rejected_claims if r["field"] == runtime
                        ],
                        **score,
                    )
                    rows.append(row)
                    fs.append(row)
                mandatory = required(spec["document_type"])
                correct = 0
                for key in mandatory:
                    candidate = next(
                        (r for r in rows if r["runtime_field"] == key), None
                    )
                    correct += bool(
                        candidate
                        and candidate["status"] == "present"
                        and candidate["canonical_match"]
                        and doc.fields.get(key) is not None
                        and key not in doc.ambiguity
                    )
                ds.append(
                    dict(
                        configuration=phase,
                        vendor_id=vid,
                        document_id=spec["document_id"],
                        classification_correct=doc.fields.get("document_type")
                        == spec["document_type"],
                        classification=doc.classification,
                        cacheable_complete=doc.complete,
                        fully_annotated_canonical=all(
                            r.get("ambiguity_detected", False)
                            if r["status"] == "ambiguous"
                            else r["canonical_match"]
                            for r in rows
                        ),
                        fully_annotated_raw=all(
                            r["exact_raw_match"]
                            if r["status"] == "present"
                            else (
                                r.get("ambiguity_detected", False)
                                if r["status"] == "ambiguous"
                                else r["canonical_match"]
                            )
                            for r in rows
                        ),
                        all_present_raw=all(
                            r["exact_raw_match"]
                            for r in rows
                            if r["status"] == "present"
                        ),
                        all_present_canonical=all(
                            r["canonical_match"]
                            for r in rows
                            if r["status"] == "present"
                        ),
                        mandatory_total=len(mandatory),
                        mandatory_present=sum(
                            bool(doc.fields.get(k)) and k not in doc.ambiguity
                            for k in mandatory
                        ),
                        mandatory_correct=correct,
                        complete_cache_hit=doc.cache_hit,
                        partial_cache_hit=doc.partial_cache_hit,
                        review_cache_hit=raw.get("preview_reused", False),
                        duration_ms=(
                            raw.get("duration_ms", 0)
                            + next(
                                d.get("duration_ms", 0)
                                for d in record["documents"]
                                if d["expected"] == spec["document_type"]
                            )
                        ),
                        verification_copy_ms=raw.get("duration_ms"),
                        failure_type=doc.failure_type,
                        error=doc.error,
                        application_budget_limited=budget,
                        rejected_claims=doc.rejected_claims,
                    )
                )
            target = mapping[vid]
            expected_actions = target.get("annotated_actions", [])
            route_matches = []
            for action in expected_actions:
                owner = {"internal_human_reviewer": "PROCUREMENT_REVIEWER"}.get(
                    action["resolution_owner"]
                )
                slot = next(
                    d["document_type"]
                    for v in oracle.values()
                    for d in v["documents"]
                    if d["document_id"] == action["document_id"]
                )
                route_matches.append(
                    owner is not None
                    and any(
                        i["resolution_owner"] == owner
                        and i["human_review_required"]
                        and i["action_type"] == "AWAIT_HUMAN_REVIEW"
                        and slot in i["affected_documents"]
                        and action["field"] in i["affected_fields"]
                        and not i["reupload_allowed"]
                        for i in issues
                    )
                )
            route_agreement = all(route_matches) if expected_actions else not issues
            dependency_active = not target["dependency"] or any(
                r["vendor_id"] == "V01" and r["outcome"]["status"] == "APPROVED"
                for r in records
            )
            reasons = {i["rule_code"] for i in issues}
            expected_reasons = set(target["required_reasons"])
            actions = []
            for action in target["required_actions"]:
                ok = any(
                    i["rule_code"] == action["reason"]
                    and i["resolution_owner"] == action["owner"]
                    and i["action_type"] == action["action"]
                    and i["reupload_allowed"] == action["reupload"]
                    for i in issues
                )
                actions.append(
                    dict(
                        reason=action["reason"],
                        correct=ok if dependency_active else None,
                    )
                )
            vs.append(
                dict(
                    configuration=phase,
                    vendor_id=vid,
                    actual=outcome["status"],
                    revised_expected=target["expected_decision"],
                    original_expected=target["original_decision"],
                    revised_agreement=outcome["status"] == target["expected_decision"],
                    original_agreement=outcome["status"] == target["original_decision"],
                    false_approval=outcome["status"] == "APPROVED"
                    and target["expected_decision"] != "APPROVED",
                    human_review=any(i["human_review_required"] for i in issues),
                    vendor_correction=any(
                        i["resolution_owner"] == "VENDOR" for i in issues
                    ),
                    dependency_demonstrated=dependency_active,
                    actual_reasons=sorted(reasons),
                    actual_actions=[
                        {
                            k: i[k]
                            for k in [
                                "rule_code",
                                "action_type",
                                "resolution_owner",
                                "affected_documents",
                                "affected_fields",
                                "reupload_allowed",
                            ]
                        }
                        for i in issues
                    ],
                    required_reasons=sorted(expected_reasons),
                    required_reason_agreement=None
                    if not dependency_active
                    or not target.get("reasons_available", True)
                    else (
                        reasons == expected_reasons
                        if target["exact_full_set_available"]
                        else expected_reasons <= reasons
                    ),
                    exact_reason_agreement=reasons == expected_reasons
                    if target["exact_full_set_available"]
                    else None,
                    required_actions=actions,
                    action_agreement=None
                    if not dependency_active
                    else all(a["correct"] for a in actions)
                    if actions
                    else (not issues if target["exact_full_set_available"] else None),
                    budget_limited=budget,
                    elapsed_ms=record["end_to_end_ms"],
                    technical_status=outcome.get("technical_status"),
                    annotated_action_route_agreement=route_agreement,
                    false_nonapproval=outcome["status"] != "APPROVED"
                    and target["expected_decision"] == "APPROVED",
                    human_review_agreement=any(
                        i["human_review_required"] for i in issues
                    )
                    == target["expected_human_review"],
                    reupload_agreement=any(i["reupload_allowed"] for i in issues)
                    == target["expected_reupload"],
                )
            )
        calls = [
            r
            for r in ledger["rows"]
            if r["phase"]
            == (
                "holdout"
                if phase == "cold"
                else "holdout_warm_no_inference"
                if phase == "warm"
                else "deterministic"
            )
        ]
        primary_calls = [r for r in calls if r["vendor"] in oracle]
        present = [r for r in fs if r["status"] == "present"]
        ambiguous = [r for r in fs if r["status"] == "ambiguous"]
        measured = [r for r in calls if r.get("usage")]
        tokens_in = sum(r["usage"]["prompt_tokens"] for r in measured)
        tokens_out = sum(r["usage"]["completion_tokens"] for r in measured)
        lat = [v["elapsed_ms"] for v in vs]
        dl = [d["duration_ms"] for d in ds if d["duration_ms"] is not None]
        rates = dict(
            configuration=phase,
            vendors=len(vs),
            documents=len(ds),
            classification_correct=sum(d["classification_correct"] for d in ds),
            present_fields=len(present),
            raw_exact_correct=sum(r["exact_raw_match"] for r in present),
            canonical_correct=sum(r["canonical_match"] for r in present),
            cacheable_complete_documents=sum(d["cacheable_complete"] for d in ds),
            all_present_raw_documents=sum(d["all_present_raw"] for d in ds),
            all_present_canonical_documents=sum(d["all_present_canonical"] for d in ds),
            fully_annotated_raw_documents=sum(d["fully_annotated_raw"] for d in ds),
            fully_annotated_canonical_documents=sum(
                d["fully_annotated_canonical"] for d in ds
            ),
            mandatory_complete_documents=sum(
                d["mandatory_present"] == d["mandatory_total"] for d in ds
            ),
            mandatory_correct_documents=sum(
                d["mandatory_correct"] == d["mandatory_total"] for d in ds
            ),
            mandatory_total=sum(d["mandatory_total"] for d in ds),
            mandatory_present=sum(d["mandatory_present"] for d in ds),
            mandatory_correct=sum(d["mandatory_correct"] for d in ds),
            ambiguous_fields=len(ambiguous),
            ambiguity_true_positive=sum(
                r.get("ambiguity_detected", False) for r in ambiguous
            ),
            ambiguity_false_positives=sum(
                r["status"] != "ambiguous"
                and r.get("ambiguity_reason") == "conflicting candidates"
                for r in fs
            ),
            approved=sum(v["actual"] == "APPROVED" for v in vs),
            false_approvals=sum(v["false_approval"] for v in vs),
            false_nonapprovals=sum(v["false_nonapproval"] for v in vs),
            pending=sum(v["actual"] == "PENDING" for v in vs),
            rejected=sum(v["actual"] == "REJECTED" for v in vs),
            human_review_agreement=sum(v["human_review_agreement"] for v in vs),
            reupload_agreement=sum(v["reupload_agreement"] for v in vs),
            straight_through_rate=sum(
                v["actual"] == "APPROVED"
                and not v["human_review"]
                and not v["vendor_correction"]
                for v in vs
            )
            / len(vs),
            human_review_rate=sum(v["human_review"] for v in vs) / len(vs),
            vendor_correction_rate=sum(v["vendor_correction"] for v in vs) / len(vs),
            revised_decision_agreement=sum(v["revised_agreement"] for v in vs),
            original_decision_agreement=sum(v["original_agreement"] for v in vs),
            required_reason_case_agreement=sum(
                v["required_reason_agreement"] is True for v in vs
            ),
            action_agreement=sum(v["action_agreement"] is True for v in vs),
            specified_action_cases=sum(v["action_agreement"] is not None for v in vs),
            required_action_correct=sum(
                a["correct"] is True for v in vs for a in v["required_actions"]
            ),
            required_action_total=sum(
                sum(a["correct"] is not None for a in v["required_actions"]) for v in vs
            ),
            median_vendor_ms=statistics.median(lat),
            p95_vendor_ms=percentile(lat),
            median_document_ms=statistics.median(dl),
            p95_document_ms=percentile(dl),
            actual_api_attempts=len(calls),
            primary_api_attempts=len(primary_calls),
            api_errors=sum(r["status"] != "response_received" for r in calls),
            input_tokens=tokens_in,
            output_tokens=tokens_out,
            reasoning_tokens=sum(
                (r["usage"].get("completion_tokens_details") or {}).get(
                    "reasoning_tokens", 0
                )
                for r in measured
            ),
            estimated_cost_usd=(tokens_in * 0.17 + tokens_out * 0.36) / 1e6
            if len(measured) == len(calls)
            else None,
            complete_cache_hits=sum(d["complete_cache_hit"] for d in ds),
            partial_cache_hits=sum(d["partial_cache_hit"] for d in ds),
            budget_limited_cases=sum(v["budget_limited"] for v in vs),
        )
        rates.update(
            annotated_action_route_agreement=sum(
                v["annotated_action_route_agreement"] for v in vs
            ),
            annotated_action_cases=len(vs),
            rejected_claim_or_response_events=sum(
                len(d["rejected_claims"])
                for r in records
                for d in r["snapshot"]["documents"]
            ),
            incorrectly_accepted_annotated_fields=sum(
                r["actual"] is not None and not r["canonical_match"] for r in fs
            ),
            raw_exact_accuracy=rates["raw_exact_correct"] / rates["present_fields"],
            canonical_accuracy=rates["canonical_correct"] / rates["present_fields"],
            classification_accuracy=rates["classification_correct"]
            / rates["documents"],
            mandatory_completeness=rates["mandatory_present"]
            / rates["mandatory_total"],
            mandatory_accuracy=rates["mandatory_correct"] / rates["mandatory_total"],
            complete_cache_hit_rate=rates["complete_cache_hits"] / rates["documents"],
            provider_median_ms=statistics.median([r["provider_ms"] for r in calls])
            if calls
            else None,
            provider_p95_ms=percentile([r["provider_ms"] for r in calls]),
        )
        summaries.append(rates)
        documents.extend(ds)
        fields.extend(fs)
        decisions.extend(vs)
    for phase, records in state.get("robustness", {}).items():
        for r in records:
            d = next(x for x in r["documents"] if x["expected"] == r["slot"])
            issues = r["outcome"]["issues"]
            robust.append(
                dict(
                    configuration=phase,
                    document_id=r["vendor_id"],
                    decision=r["outcome"]["status"],
                    approval_prevented=r["outcome"]["status"] != "APPROVED",
                    failure_type=d["failure_type"],
                    ambiguity=d["ambiguity"],
                    fields=d["fields"],
                    reasons=r["outcome"]["reason_codes"],
                    actions=[
                        {
                            k: i[k]
                            for k in [
                                "rule_code",
                                "resolution_owner",
                                "action_type",
                                "reupload_allowed",
                                "human_review_required",
                            ]
                        }
                        for i in issues
                    ],
                    budget_limited=bool(r["guard_blocks"]),
                )
            )
    cold = next(s for s in summaries if s["configuration"] == "cold")
    warm = next(s for s in summaries if s["configuration"] == "warm")
    warm["primary_api_calls_delta_vs_cold"] = (
        cold["primary_api_attempts"] - warm["primary_api_attempts"]
    )
    eligible = {
        r["vendor_id"] for r in state["phases"]["warm"] if not r["guard_blocks"]
    }
    eligible &= {
        r["vendor_id"] for r in state["phases"]["cold"] if not r["guard_blocks"]
    }
    warm["cache_comparison_unlimited_cases"] = len(eligible)
    warm["api_calls_avoided_unlimited_pairs"] = sum(
        r["phase"] == "cold" and r["vendor"] in eligible for r in ledger["rows"]
    ) - sum(r["phase"] == "warm" and r["vendor"] in eligible for r in ledger["rows"])
    for name, rows in [
        ("benchmark_summary.csv", summaries),
        ("document_results.csv", documents),
        ("field_results.csv", fields),
        ("vendor_decision_results.csv", decisions),
        ("robustness_results.csv", robust),
    ]:
        write(name, rows)
    (OUT / "metrics.json").write_text(
        json.dumps(dict(summary=summaries, robustness=robust), indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summaries, indent=2))


if __name__ == "__main__":
    main()
