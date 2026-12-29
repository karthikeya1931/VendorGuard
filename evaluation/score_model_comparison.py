"""Post-run scoring only; never called by extraction."""

import csv
import json
from pathlib import Path
from vendorguard.parser import required
from vendorguard.validators import normalize
from evaluation.holdout import compare_value, FIELD_MAP


def main():
    out = Path("benchmark_results/controlled-model-comparison")
    records = json.loads((out / "results.json").read_text())
    attempts = json.loads((out / "attempts.json").read_text())
    fixture = Path("tests/fixtures/vendorguard_test_dataset")
    truth = json.loads((fixture / "ground_truth.json").read_text())
    expected_b1 = truth["documents"][truth["cases"][1]["document_ids"][2]][
        "expected_extraction"
    ]
    dev = json.loads(
        Path("benchmarks/vendorguard_holdout_dataset/ground_truth.json").read_text()
    )
    expected = {}
    for vendor in dev["vendors"]:
        for doc in vendor["documents"]:
            if doc["document_id"] in {"V03-bank_verification", "V04-bank_verification"}:
                expected[doc["document_id"]] = doc
    field_rows = []
    summary = []
    for row in records:
        if "model" not in row:
            continue
        model, task, d = row["model"], row["task"], row["result"]
        stats = dict(
            model=model,
            task=task,
            elapsed_ms=row["elapsed_ms"],
            attempts=row["attempts"],
        )
        if task == "V05_classification":
            stats.update(
                classification_correct=d["classification"] == "GST"
                and bool(d["classification_evidence"]),
                evidence_quotes=len(d["classification_evidence"]),
                rejected_claims=len(d["rejected_claims"]),
            )
        elif task in {"B1_bank", "V03_difficult"}:
            if task == "B1_bank":
                target = {
                    k: v
                    for k, v in expected_b1.items()
                    if k != "document_type" and v is not None
                }
            else:
                target = {
                    (
                        "account_holder_name"
                        if k == "legal_name"
                        else FIELD_MAP.get(k, k)
                    ): v["canonical_value"]
                    for k, v in expected["V03-bank_verification"]["fields"].items()
                    if v["status"] == "present"
                }
            correct = 0
            for key, value in target.items():
                actual = d["fields"].get(key)
                match = compare_value(key, actual) == compare_value(key, value)
                field_rows.append(
                    dict(
                        model=model,
                        task=task,
                        field=key,
                        expected=value,
                        actual=actual,
                        correct=match,
                        policy_equivalent=normalize(key, actual)
                        == normalize(key, value)
                        if actual is not None
                        else False,
                    )
                )
                correct += match
            req = required("bank_verification")
            stats.update(
                correct_present=correct,
                present_total=len(target),
                mandatory_present=sum(
                    bool(d["fields"].get(k)) and k not in d["ambiguity"] for k in req
                ),
                mandatory_total=len(req),
                complete=d["complete"],
                rejected_claims=len(d["rejected_claims"]),
            )
            claims = [c for c in d["semantic_candidates"] if c.get("value") is not None]
            accepted = sum(
                d["raw_values"].get(c["field"]) == c["value"]
                and d["strategies"].get(c["field"]) == "semantic"
                for c in claims
            )
            stats.update(
                nonnull_semantic_claims=len(claims), accepted_semantic_claims=accepted
            )
        elif task == "V04_targeted":
            value = expected["V04-bank_verification"]["fields"]["bank_name"][
                "canonical_value"
            ]
            claims = d.get("claims", [])
            match = any(
                compare_value("bank_name", c.get("accepted_value"))
                == compare_value("bank_name", value)
                for c in claims
            )
            stats.update(
                correct_present=int(match),
                present_total=1,
                nonnull_semantic_claims=sum(c.get("value") is not None for c in claims),
                accepted_semantic_claims=sum("accepted_value" in c for c in claims),
                rejected_claims=sum(bool(c.get("rejected")) for c in claims),
            )
            field_rows.append(
                dict(
                    model=model,
                    task=task,
                    field="bank_name",
                    expected=value,
                    actual=[c.get("accepted_value") for c in claims],
                    correct=match,
                )
            )
        elif task == "B1_onboarding":
            stats["decision"] = d["status"]
        elif task == "B1_warm":
            stats.update(cache_hit=d["cache_hit"], complete=d["complete"])
        summary.append(stats)
    (out / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with (out / "field_results.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "model",
                "task",
                "field",
                "expected",
                "actual",
                "correct",
                "policy_equivalent",
            ],
        )
        writer.writeheader()
        writer.writerows(field_rows)
    totals = []
    for model in ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]:
        rows = [r for r in attempts if r["model"] == model]
        scores = [r for r in summary if r["model"] == model]
        i = sum((r.get("usage") or {}).get("prompt_tokens", 0) for r in rows)
        o = sum((r.get("usage") or {}).get("completion_tokens", 0) for r in rows)
        prices = (0.17, 0.36) if model == "openai/gpt-oss-20b" else (0.33, 0.71)
        totals.append(
            dict(
                model=model,
                attempts=len(rows),
                provider_errors=sum(r["status"] != "response_received" for r in rows),
                input_tokens=i,
                output_tokens=o,
                reasoning_tokens=sum(
                    ((r.get("usage") or {}).get("completion_tokens_details") or {}).get(
                        "reasoning_tokens", 0
                    )
                    for r in rows
                ),
                estimated_cost_usd=(i * prices[0] + o * prices[1]) / 1e6,
                correct_present=sum(r.get("correct_present", 0) for r in scores),
                present_total=sum(r.get("present_total", 0) for r in scores),
                provider_latency_ms=[r["latency_ms"] for r in rows],
            )
        )
    (out / "totals.json").write_text(json.dumps(totals, indent=2), encoding="utf-8")
    print(json.dumps(dict(totals=totals, metrics=summary), indent=2))


if __name__ == "__main__":
    main()
