"""Explicitly authorized four-document pilot; max 8 attempts / $0.03 estimate."""

from dataclasses import replace, asdict
import json
import os
from pathlib import Path
from time import perf_counter
from urllib.error import HTTPError
from vendorguard.config import load_local
from vendorguard import execution
from vendorguard.execution import Budget
from vendorguard.parser import TYPES
from vendorguard.router import route
from vendorguard.semantic import Settings, groq
from vendorguard.workflow import POLICY_VERSION
from evaluation.holdout import score_document

SELECTION = [
    (
        "vendors/V05/gst_certificate.pdf",
        TYPES[0],
        "Unknown deterministic classification / multipage",
    ),
    ("vendors/V04/bank_verification.pdf", TYPES[2], "Narrative bank information"),
    (
        "vendors/V03/bank_verification.pdf",
        TYPES[2],
        "Multiple missing mandatory fields",
    ),
    (
        "vendors/V08/gst_certificate.pdf",
        TYPES[0],
        "Targeted isolated validity-start field",
    ),
]


class StopPilot(BaseException):
    pass


class Meter:
    def __init__(self, cfg, path):
        self.cfg, self.path = cfg, path
        self.rows = []
        self.document = ""
        self.phase = "cold"

    def __call__(self, payload, timeout):
        # Reserve an intentionally conservative unknown-usage allowance per attempt.
        allowance = (
            (len(json.dumps(payload).encode()) + self.cfg.tokens + 256)
            * max(self.cfg.input_price, self.cfg.output_price)
            / 1_000_000
        )
        reserved = sum(
            r["estimated_cost_usd"]
            if r["estimated_cost_usd"] is not None
            else r["reserved_cost_usd"]
            for r in self.rows
        )
        if len(self.rows) >= 8 or reserved + allowance > 0.03:
            raise StopPilot("Authorized attempt/spend budget exhausted")
        wait = execution.pace(self.cfg)
        if wait:
            raise StopPilot("Pacing requires deferred retry; no extra paid request")
        row = dict(
            attempt=len(self.rows) + 1,
            document=self.document,
            phase=self.phase,
            status="started",
            input_tokens=None,
            output_tokens=None,
            estimated_cost_usd=None,
            reserved_cost_usd=allowance,
        )
        self.rows.append(row)
        start = perf_counter()
        try:
            response = groq(payload, timeout)
            usage = response.get("usage") or {}
            row["status"] = "response_received"
            row["provider_rate_limit"] = response.get("_provider_rate_limit", {})
            row["finish_reason"] = response.get("choices", [{}])[0].get("finish_reason")
            if all(
                type(usage.get(k)) is int
                for k in ("prompt_tokens", "completion_tokens")
            ):
                row.update(
                    input_tokens=usage["prompt_tokens"],
                    output_tokens=usage["completion_tokens"],
                )
                row["estimated_cost_usd"] = (
                    usage["prompt_tokens"] * self.cfg.input_price
                    + usage["completion_tokens"] * self.cfg.output_price
                ) / 1_000_000
            return response
        except HTTPError as exc:
            row["status"] = "http_" + str(exc.code)
            row["provider_rate_limit"] = execution.metadata(exc, read_body=False)
            raise
        except OSError:
            row["status"] = "transport_failure"
            raise
        finally:
            row["latency_ms"] = (perf_counter() - start) * 1000
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            print(
                f"Pilot attempt {row['attempt']}/8 | {row['document']} | {row['status']} | {row['latency_ms']:.0f} ms",
                flush=True,
            )


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approved-live", action="store_true")
    args = parser.parse_args()
    if not args.approved_live:
        parser.error("Explicit authorization flag required")
    out = Path("benchmark_results/policy-5-0-live-pilot")
    if out.exists():
        raise ValueError("Refuse automatic pilot rerun")
    load_local()
    cfg = replace(
        Settings(), enabled=True, max_cost=0.03, total_tokens=65536, total_seconds=180
    )
    if (
        cfg.provider != "groq"
        or cfg.model != "openai/gpt-oss-20b"
        or not os.getenv("LLM_API_KEY")
    ):
        raise ValueError("Configured authorized model/credentials required")
    os.environ["EMAIL_ENABLED"] = "false"
    out.mkdir(parents=True)
    meter = Meter(cfg, out / "api_attempts.jsonl")
    budget = Budget(8)
    report = dict(
        mode="LIVE_DEVELOPMENT_PILOT_NOT_INDEPENDENT_HOLDOUT",
        policy_version=POLICY_VERSION,
        model=cfg.model,
        settings=asdict(cfg),
        selection=[dict(path=p, slot=k, purpose=s) for p, k, s in SELECTION],
        cold=[],
        resume_or_warm=[],
        stop_reason=None,
    )
    root = Path("benchmarks/vendorguard_holdout_dataset")
    db = out / "pilot.db"

    def save():
        report["api_attempts"] = meter.rows
        (out / "results.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )

    try:
        for path, kind, purpose in SELECTION:
            meter.document = path
            start = perf_counter()
            doc = route((root / path).read_bytes(), kind, db, cfg, meter, budget)
            report["cold"].append(
                dict(
                    path=path,
                    slot=kind,
                    purpose=purpose,
                    document=doc.model_dump(),
                    wall_ms=(perf_counter() - start) * 1000,
                )
            )
            save()
            errors = [
                r
                for r in meter.rows
                if r["status"] not in {"response_received", "started"}
            ]
            daily = any(
                a.get("rate_limit", {}).get("category") == "DAILY_QUOTA"
                for a in doc.api_attempts
            )
            if (
                daily
                or len(errors) >= 2
                or any(
                    r["status"]
                    in {"http_400", "http_401", "http_403", "http_404", "http_422"}
                    for r in errors
                )
            ):
                report["stop_reason"] = (
                    "Quota/persistent errors/configuration failure; no unproductive extra calls"
                )
                break
            if doc.retry_not_before > 0:
                report["stop_reason"] = (
                    "Provider reset/cooldown requires later retry; stopped early"
                )
                break
        meter.phase = "resume_or_warm"
        for original in report["cold"]:
            # Completed cache entries can still be audited without spending after a stop.
            if report["stop_reason"] and not original["document"]["complete"]:
                continue
            meter.document = original["path"]
            start = perf_counter()
            doc = route(
                (root / original["path"]).read_bytes(),
                original["slot"],
                db,
                cfg,
                meter,
                budget,
            )
            report["resume_or_warm"].append(
                dict(
                    path=original["path"],
                    document=doc.model_dump(),
                    wall_ms=(perf_counter() - start) * 1000,
                )
            )
            save()
            if doc.retry_not_before > 0:
                break
    except StopPilot as exc:
        report["stop_reason"] = str(exc)
    finally:
        save()
    # Ground truth is loaded only AFTER production routing; never supplied to it.
    ground = json.loads((root / "ground_truth.json").read_text())
    specs = {d["path"]: d for v in ground["vendors"] for d in v["documents"]}
    for group in ("cold", "resume_or_warm"):
        for record in report[group]:
            record["field_scores"] = score_document(
                specs[record["path"]], record["document"]
            )
    report["known_input_tokens"] = sum(r["input_tokens"] or 0 for r in meter.rows)
    report["known_output_tokens"] = sum(r["output_tokens"] or 0 for r in meter.rows)
    report["known_cost_subtotal_usd"] = sum(
        r["estimated_cost_usd"] or 0 for r in meter.rows
    )
    report["usage_unavailable_attempts"] = sum(
        r["input_tokens"] is None for r in meter.rows
    )
    report["total_estimated_cost_usd"] = (
        report["known_cost_subtotal_usd"]
        if not report["usage_unavailable_attempts"]
        else None
    )
    save()
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "stop_reason",
                    "known_input_tokens",
                    "known_output_tokens",
                    "known_cost_subtotal_usd",
                    "usage_unavailable_attempts",
                )
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
