"""Approved frozen model comparison; no runtime ground-truth inputs."""

import argparse
from dataclasses import replace
from datetime import date
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter, sleep, monotonic
from vendorguard.config import load_local
from vendorguard.semantic import Settings, targeted_payload, request, grounded
from vendorguard.schemas import Document
from vendorguard.parser import TYPES, extract
from vendorguard.document_ai import classify
from vendorguard.router import route
from vendorguard.execution import Budget
from evaluation.semantic_diagnostic import DiagnosticClient, StopDiagnostic

MODELS = ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]
PRICES = {MODELS[0]: (0.17, 0.36), MODELS[1]: (0.33, 0.71)}


class Meter(DiagnosticClient):
    def __init__(self, cfg, out):
        super().__init__(cfg, out, max_attempts=14, max_cost=0.1)
        self.stage = ""
        self.history = []

    def __call__(self, payload, timeout):
        model = payload["model"]
        if model not in MODELS or sum(r.get("model") == model for r in self.rows) >= 8:
            raise StopDiagnostic("Model allowance exhausted")
        size = len(json.dumps(payload).encode())
        if size > 16000 or payload["max_completion_tokens"] > 2400:
            raise StopDiagnostic("Payload exceeds frozen comparison budget")
        self.cfg = replace(
            self.cfg,
            model=model,
            input_price=PRICES[model][0],
            output_price=PRICES[model][1],
        )
        # Conservative rolling TPM reservation; returned counters are measured separately.
        estimate = size + payload["max_completion_tokens"] + 256
        if estimate > 8000:
            raise StopDiagnostic("Single request exceeds conservative TPM allowance")
        while True:
            now = monotonic()
            active = [x for x in self.history if x[0] == model and now - x[1] < 60]
            if sum(x[2] for x in active) + estimate <= 8000:
                break
            sleep(min(10, max(0.1, 60 - (now - active[0][1]))))
        before = len(self.rows)
        try:
            return super().__call__(payload, timeout)
        finally:
            if len(self.rows) > before:
                self.history.append((model, monotonic(), estimate))
                self.rows[-1].update(model=model, stage=self.stage)
                (self.out / "attempts.json").write_text(
                    json.dumps(self.rows, indent=2), encoding="utf-8"
                )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--approved-live", action="store_true")
    if not parser.parse_args().approved_live:
        parser.error("Explicit approval required")
    load_local()
    out = Path("benchmark_results/controlled-model-comparison")
    if (out / "results.json").exists():
        raise ValueError("Refusing to overwrite previous results")
    # Preflight already completed and recorded; do not replay it.
    availability = json.loads((out / "availability.json").read_text())
    if not all(availability.get(m) for m in MODELS):
        raise ValueError("Both models require verified account visibility")
    frozen = {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in Path("vendorguard").glob("*")
        if p.is_file()
    }
    (out / "frozen_runtime_hashes.json").write_text(json.dumps(frozen, indent=2))
    os.environ.update(
        LLM_ENABLED="true",
        EMAIL_ENABLED="false",
        LLM_REASONING_EFFORT="low",
        LLM_DOCUMENT_OUTPUT_TOKENS="2400",
        LLM_MAX_OUTPUT_TOKENS="1800",
        LLM_MAX_INPUT_CHARS="8000",
        LLM_MAX_CALLS="6",
        LLM_MAX_COST_USD=".10",
    )
    cfgs = {
        m: replace(
            Settings(),
            model=m,
            enabled=True,
            max_cost=0.1,
            total_tokens=100000,
            total_seconds=1200,
            input_price=PRICES[m][0],
            output_price=PRICES[m][1],
        )
        for m in MODELS
    }
    meter = Meter(cfgs[MODELS[0]], out)
    budget = Budget(16)
    results = []
    dev = Path("benchmarks/vendorguard_holdout_dataset/vendors")
    fixture = Path("tests/fixtures/vendorguard_test_dataset")
    # Form metadata is normal applicant input. Only bytes enter extraction/model calls.
    truth = json.loads((fixture / "ground_truth.json").read_text())
    b1 = truth["cases"][1]
    bfiles = [
        (fixture / truth["documents"][k]["path"]).read_bytes()
        for k in b1["document_ids"]
    ]

    def save():
        (out / "results.json").write_text(
            json.dumps(results, indent=2), encoding="utf-8"
        )

    def task(label, model, operation):
        meter.stage = label
        start = perf_counter()
        before = len(meter.rows)
        print("START", label, model, flush=True)
        value = operation()
        row = dict(
            task=label,
            model=model,
            elapsed_ms=(perf_counter() - start) * 1000,
            attempts=len(meter.rows) - before,
            result=value,
        )
        results.append(row)
        save()
        print("DONE", label, model, "attempts", row["attempts"], flush=True)
        return value

    try:
        for m in MODELS:

            def classification():
                source = []
                doc = extract(
                    (dev / "V05/gst_certificate.pdf").read_bytes(), source=source
                )
                classify(doc, source, cfgs[m], meter, budget)
                return doc.model_dump()

            task("V05_classification", m, classification)
        bdocs = {}
        for m in MODELS:
            bdocs[m] = task(
                "B1_bank",
                m,
                lambda: route(
                    bfiles[2],
                    TYPES[2],
                    out / (m.split("/")[-1] + ".db"),
                    cfgs[m],
                    meter,
                    budget,
                ).model_dump(),
            )
        for m in MODELS:
            if bdocs[m]["complete"]:
                from vendorguard.workflow import run

                os.environ.update(
                    LLM_MODEL=m,
                    LLM_INPUT_USD_PER_MILLION=str(PRICES[m][0]),
                    LLM_OUTPUT_USD_PER_MILLION=str(PRICES[m][1]),
                    DB_PATH=str(out / (m.split("/")[-1] + ".db")),
                )
                task(
                    "B1_onboarding",
                    m,
                    lambda: run(
                        b1["form_input"], bfiles, today=date(2026, 12, 26), client=meter
                    ).model_dump(mode="json"),
                )
                task(
                    "B1_warm",
                    m,
                    lambda: route(
                        bfiles[2],
                        TYPES[2],
                        out / (m.split("/")[-1] + ".db"),
                        cfgs[m],
                        meter,
                        budget,
                    ).model_dump(),
                )
        for m in MODELS:

            def targeted():
                pages = []
                extract((dev / "V04/bank_verification.pdf").read_bytes(), source=pages)
                doc = Document()
                payload, model, context = targeted_payload(
                    pages, ["bank_name"], cfgs[m]
                )
                response = request(doc, payload, cfgs[m], meter, budget)
                claims = []
                if response:
                    choice = response["choices"][0]
                    if choice.get("finish_reason") == "length":
                        return dict(
                            error="TRUNCATED_RESPONSE", document=doc.model_dump()
                        )
                    reply = model.model_validate_json(choice["message"]["content"])
                    for claim in reply.claims:
                        item = claim.model_dump()
                        try:
                            item["accepted_value"] = grounded(claim, context)
                            grounded(claim, dict(enumerate(pages, 1)))
                        except (ValueError, KeyError):
                            item["rejected"] = True
                        claims.append(item)
                return dict(claims=claims, document=doc.model_dump())

            task("V04_targeted", m, targeted)
        for m in MODELS:
            task(
                "V03_difficult",
                m,
                lambda: route(
                    (dev / "V03/bank_verification.pdf").read_bytes(),
                    TYPES[2],
                    out / (m.split("/")[-1] + ".db"),
                    cfgs[m],
                    meter,
                    budget,
                ).model_dump(),
            )
    except StopDiagnostic:
        results.append(
            dict(stop="Bounded guard stopped comparison; remaining stages not run")
        )
        save()
    finally:
        (out / "budget.json").write_text(
            json.dumps(
                dict(
                    attempts=len(meter.rows),
                    reserved_cost_usd=meter.reserved,
                    max_attempts=16,
                    max_estimated_usd=0.1,
                ),
                indent=2,
            )
        )
        assert all(
            hashlib.sha256(Path(p).read_bytes()).hexdigest() == h
            for p, h in frozen.items()
        )


if __name__ == "__main__":
    main()
