"""Explicitly approved focused validation: 12 attempts / $0.05 estimated maximum."""

import argparse
import json
import os
from pathlib import Path
from dataclasses import replace
from datetime import date
from vendorguard.config import load_local
from vendorguard.semantic import Settings, targeted_payload, request, grounded
from vendorguard.schemas import Document
from vendorguard.parser import TYPES
from vendorguard.router import route
from vendorguard.execution import Budget
from evaluation.semantic_diagnostic import DiagnosticClient, StopDiagnostic


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--approved-live", action="store_true")
    if not parser.parse_args().approved_live:
        parser.error("Explicit approval required")
    load_local()
    cfg = replace(
        Settings(),
        enabled=True,
        retries=1,
        max_cost=0.05,
        total_tokens=100000,
        total_seconds=240,
        tokens=1800,
        document_tokens=2400,
        reasoning_effort="low",
    )
    if cfg.model != "openai/gpt-oss-20b" or not os.getenv("LLM_API_KEY"):
        raise ValueError("Authorized model/credentials required")
    out = Path("benchmark_results/final-semantic-validation")
    out.mkdir(exist_ok=False, parents=True)
    client = DiagnosticClient(cfg, out, max_attempts=12, max_cost=0.05)
    budget = Budget(12)
    results = {}
    try:
        import pymupdf

        root = Path("benchmarks/vendorguard_holdout_dataset/vendors")
        with pymupdf.open(root / "V04/bank_verification.pdf") as pdf:
            pages = [p.get_text() for p in pdf]
        doc = Document()
        payload, model, context = targeted_payload(pages, ["bank_name"], cfg)
        response = request(doc, payload, cfg, client, budget)
        if response:
            reply = model.model_validate_json(
                response["choices"][0]["message"]["content"]
            )
            values = []
            for claim in reply.claims:
                if claim.value is not None:
                    grounded(claim, context)
                    values.append(grounded(claim, dict(enumerate(pages, 1))))
            results["targeted"] = dict(values=values, document=doc.model_dump())
        data = (root / "V05/gst_certificate.pdf").read_bytes()
        doc = route(data, TYPES[0], out / "isolated.db", cfg, client, budget)
        results["gst"] = doc.model_dump()
        if doc.complete:
            before = len(client.rows)
            warm = route(data, TYPES[0], out / "isolated.db", cfg, client, budget)
            results["gst_warm"] = dict(
                document=warm.model_dump(), extra_calls=len(client.rows) - before
            )
        else:
            results["gst_warm"] = "NOT_DEMONSTRATED_INCOMPLETE"
        # Actual onboarding uses synthetic regression input, never supplied to extraction/model.
        from vendorguard.workflow import run

        fixture = Path("tests/fixtures/vendorguard_test_dataset")
        truth = json.loads((fixture / "ground_truth.json").read_text())
        case = truth["cases"][1]
        pdfs = [
            (fixture / truth["documents"][k]["path"]).read_bytes()
            for k in case["document_ids"]
        ]
        os.environ["DB_PATH"] = str(out / "onboarding.db")
        os.environ["EMAIL_ENABLED"] = "false"
        result = run(
            case["form_input"],
            pdfs,
            today=date(2026, 12, 26),
            client=client,
        )
        results["onboarding"] = result.model_dump(mode="json")
    except (
        StopDiagnostic,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        OSError,
    ) as exc:
        results["stop_type"] = type(exc).__name__
    finally:
        results["attempts"] = len(client.rows)
        results["reserved_cost_usd"] = client.reserved
        (out / "results.json").write_text(
            json.dumps(results, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
