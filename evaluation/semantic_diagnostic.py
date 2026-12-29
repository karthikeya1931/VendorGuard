"""Gated staged diagnostic. Never run without new explicit user approval."""

import argparse
import io
import json
import os
from dataclasses import replace
from pathlib import Path
from time import perf_counter
from urllib.error import HTTPError
from pydantic import BaseModel, ConfigDict
from vendorguard.config import load_local
from vendorguard import execution
from vendorguard.parser import TYPES
from vendorguard.router import route
from vendorguard.schemas import Document
from vendorguard.semantic import Settings, groq, request, targeted_payload, grounded
from vendorguard.semantic_protocol import provider_schema


class Compatibility(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    ok: bool


class StopDiagnostic(BaseException):
    pass


class DiagnosticClient:
    def __init__(self, cfg, out, max_attempts=6, max_cost=0.03):
        self.cfg, self.out, self.rows = cfg, out, []
        self.max_attempts, self.max_cost = max_attempts, max_cost
        self.schema_failures = 0
        self.reserved = 0.0

    def __call__(self, payload, timeout):
        allowance = (
            len(json.dumps(payload).encode()) * self.cfg.input_price
            + payload["max_completion_tokens"] * self.cfg.output_price
        ) / 1_000_000
        if (
            len(self.rows) >= self.max_attempts
            or self.reserved + allowance > self.max_cost
        ):
            raise StopDiagnostic("Attempt or conservative expenditure budget exhausted")
        if execution.blocked_for(self.cfg, self):
            raise StopDiagnostic("Provider cooldown active")
        wait = execution.pace(self.cfg)
        if wait:
            raise StopDiagnostic("Provider pacing requires deferred execution")
        self.reserved += allowance
        index = len(self.rows) + 1
        (self.out / f"request_{index}.json").write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )
        row = dict(attempt=index, reserved_cost_usd=allowance, usage=None)
        self.rows.append(row)
        start = perf_counter()
        try:
            response = groq(payload, timeout)
            row.update(
                status="response_received",
                usage=response.get("usage"),
                rate_limit=response.get("_provider_rate_limit"),
            )
            # Retain schema content, never model chain-of-thought or request headers.
            choice = response.get("choices", [{}])[0]
            row["content"] = choice.get("message", {}).get("content")
            row["finish_reason"] = choice.get("finish_reason")
            return response
        except HTTPError as exc:
            raw = exc.read(8192)
            diagnostic = execution.metadata(
                HTTPError(exc.url, exc.code, "", exc.headers, io.BytesIO(raw))
            )
            row.update(status=f"HTTP_{exc.code}", provider=diagnostic)
            if (
                diagnostic.get("error_code") == "json_validate_failed"
                or b"json_validate_failed" in raw
            ):
                self.schema_failures += 1
                if self.schema_failures >= 2:
                    raise StopDiagnostic("Repeated provider schema failure") from None
            raise HTTPError(
                exc.url, exc.code, "", exc.headers, io.BytesIO(raw)
            ) from None
        finally:
            row["latency_ms"] = (perf_counter() - start) * 1000
            (self.out / "attempts.json").write_text(
                json.dumps(self.rows, indent=2), encoding="utf-8"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approved-live", action="store_true")
    parser.add_argument(
        "--output", default="benchmark_results/semantic-diagnostic-approved"
    )
    args = parser.parse_args()
    if not args.approved_live:
        parser.error("New user approval required before live inference")
    out = Path(args.output)
    if out.exists():
        raise ValueError("Refusing to overwrite diagnostic evidence")
    load_local()
    cfg = replace(
        Settings(),
        enabled=True,
        retries=1,
        max_cost=0.03,
        total_tokens=65536,
        total_seconds=180,
        reasoning_effort="low",
        tokens=1800,
        document_tokens=2400,
        chars=8000,
    )
    if (
        cfg.model != "openai/gpt-oss-20b"
        or cfg.provider != "groq"
        or not os.getenv("LLM_API_KEY")
    ):
        raise ValueError("Authorized configured model and credentials required")
    out.mkdir(parents=True)
    client, budget = DiagnosticClient(cfg, out), execution.Budget(6)
    results = {}
    root = Path("benchmarks/vendorguard_holdout_dataset/vendors")
    try:
        a = Document()
        payload = dict(
            model=cfg.model,
            max_completion_tokens=256,
            reasoning_effort="low",
            include_reasoning=False,
            messages=[
                dict(role="system", content="Return only schema JSON with ok true."),
                dict(role="user", content="{}"),
            ],
            response_format=dict(
                type="json_schema",
                json_schema=dict(
                    name="compatibility",
                    strict=True,
                    schema=provider_schema(Compatibility),
                ),
            ),
        )
        response = request(a, payload, cfg, client, budget)
        results["A"] = a.model_dump()
        if (
            response is None
            or response["choices"][0].get("finish_reason") == "length"
            or not Compatibility.model_validate_json(
                response["choices"][0]["message"]["content"]
            ).ok
        ):
            raise StopDiagnostic("Stage A did not establish schema compatibility")
        import pymupdf

        with pymupdf.open(root / "V04/bank_verification.pdf") as pdf:
            pages = [p.get_text() for p in pdf]
        b = Document()
        payload, model, context = targeted_payload(pages, ["bank_name"], cfg)
        response = request(b, payload, cfg, client, budget)
        if response is None or response["choices"][0].get("finish_reason") == "length":
            raise StopDiagnostic("Stage B response unavailable or truncated")
        reply = model.model_validate_json(response["choices"][0]["message"]["content"])
        if {c.field for c in reply.claims} != {"bank_name"}:
            raise StopDiagnostic("Stage B missing requested field")
        values = {grounded(c, context) for c in reply.claims if c.value is not None}
        for claim in reply.claims:
            if claim.value is not None:
                grounded(claim, dict(enumerate(pages, 1)))
        results["B"] = dict(
            document=b.model_dump(),
            claims=reply.model_dump(),
            resolved=len(values) == 1,
        )
        data = (root / "V05/gst_certificate.pdf").read_bytes()
        c = route(data, TYPES[0], out / "diagnostic.db", cfg, client, budget)
        results["C"] = c.model_dump()
        if c.complete:
            before = len(client.rows)
            d = route(data, TYPES[0], out / "diagnostic.db", cfg, client, budget)
            results["D"] = dict(
                document=d.model_dump(),
                zero_additional_calls=len(client.rows) == before,
                demonstrated=d.cache_hit,
            )
        else:
            results["D"] = dict(
                demonstrated=False, reason="Stage C incomplete; no complete-cache claim"
            )
    except (StopDiagnostic, ValueError, KeyError, IndexError, OSError) as exc:
        results["stop_type"] = type(exc).__name__
        # Do not serialize exception prose or raw provider messages.
    finally:
        results["api_attempts"] = len(client.rows)
        results["reserved_cost_usd"] = client.reserved
        (out / "results.json").write_text(
            json.dumps(results, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
