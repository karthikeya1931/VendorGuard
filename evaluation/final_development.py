"""Approved deadline-first development evaluation. Production frozen."""

import argparse
import hashlib
import io
import json
import os
import sqlite3
from pathlib import Path
from time import monotonic, perf_counter, sleep
from urllib.error import HTTPError
from vendorguard.config import load_local
from vendorguard.semantic import Settings, groq
from vendorguard import execution
from vendorguard.database import initialize
from evaluation.compare_holdout import process, fixture_companions
from evaluation.release_evaluation import load_input_package

OUT = Path("benchmark_results/final-development-decision-5-0")


class Meter:
    def __init__(self):
        self.rows = []
        self.blocked = []
        self.phase = "cold"
        self.vendor = ""
        self.history = []
        self.halted = False
        self.cfg = Settings()
        self.save()

    def save(self):
        counts = {p: sum(r["phase"] == p for r in self.rows) for p in ["cold", "warm"]}
        reserved = sum(r["reservation_usd"] for r in self.rows)
        (OUT / "persistent_ledger.json").write_text(
            json.dumps(
                dict(
                    rows=self.rows,
                    blocked=self.blocked,
                    counts=counts,
                    reserved_usd=reserved,
                    global_remaining=96 - len(self.rows),
                    holdout_reserved=24,
                    cold_remaining=60 - counts["cold"],
                    warm_remaining=12 - counts["warm"],
                ),
                indent=2,
            ),
            encoding="utf-8",
        )

    def __call__(self, payload, timeout):
        body = json.dumps(payload)
        size = len(body.encode())
        cap = payload["max_completion_tokens"]
        reservation = ((size + 256) * 0.17 + cap * 0.36) / 1e6
        source = json.loads(payload["messages"][1]["content"])
        digest = hashlib.sha256(
            json.dumps(source["pages"], sort_keys=True).encode()
        ).hexdigest()
        count = sum(r["phase"] == self.phase for r in self.rows)
        limit = 60 if self.phase == "cold" else 12
        reason = None
        if self.halted:
            reason = "PROVIDER_STOP"
        elif count >= limit or len(self.rows) >= 72:
            reason = "PHASE_ATTEMPT_BUDGET"
        elif sum(r["reservation_usd"] for r in self.rows) + reservation > 0.35:
            reason = "SPEND_BUDGET"
        elif (
            sum(r["phase"] == self.phase and r["source"] == digest for r in self.rows)
            >= 4
        ):
            reason = "DOCUMENT_ATTEMPT_BUDGET"
        elif size > 16000 or size + cap + 256 > 8000:
            reason = "SINGLE_REQUEST_CONSERVATIVE_TOKEN_LIMIT"
        if reason:
            self.blocked.append(
                dict(phase=self.phase, vendor=self.vendor, reason=reason)
            )
            self.save()
            raise OSError("Evaluation guard blocked transport")
        estimate = size + cap + 256
        while True:
            now = monotonic()
            active = [x for x in self.history if now - x[0] < 60]
            if sum(x[1] for x in active) + estimate <= 8000:
                break
            sleep(min(10, max(0.1, 60 - (now - active[0][0]))))
        cooldown = execution.blocked_for(self.cfg, self)
        if cooldown:
            self.halted = True
            raise OSError("Provider deferred")
        if execution.pace(self.cfg):
            raise OSError("Pacing deferred")
        row = dict(
            index=len(self.rows) + 1,
            phase=self.phase,
            vendor=self.vendor,
            source=digest,
            reservation_usd=reservation,
            status="started",
            usage=None,
        )
        self.rows.append(row)
        self.save()
        (OUT / f"request_{row['index']}.json").write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )
        start = perf_counter()
        try:
            response = groq(payload, timeout)
            row.update(
                status="response_received",
                usage=response.get("usage"),
                rate=response.get("_provider_rate_limit"),
                finish=response["choices"][0].get("finish_reason"),
                content=response["choices"][0]["message"].get("content"),
            )
            remaining = (
                (row["rate"] or {})
                .get("headers", {})
                .get("x-ratelimit-remaining-requests")
            )
            if remaining == "0":
                self.halted = True
            return response
        except HTTPError as exc:
            raw = exc.read(8192)
            info = execution.metadata(
                HTTPError(exc.url, exc.code, "", exc.headers, io.BytesIO(raw))
            )
            row.update(status=f"HTTP_{exc.code}", rate=info)
            if info.get("category") == "DAILY_QUOTA":
                self.halted = True
            if (
                info.get("provider_error", {}).get("code") == "json_validate_failed"
                and sum(
                    r.get("rate", {}).get("provider_error", {}).get("code")
                    == "json_validate_failed"
                    for r in self.rows
                )
                >= 2
            ):
                self.halted = True
            raise HTTPError(
                exc.url, exc.code, "", exc.headers, io.BytesIO(raw)
            ) from None
        except OSError:
            row["status"] = "transport_error"
            raise
        finally:
            row["provider_ms"] = (perf_counter() - start) * 1000
            self.history.append((monotonic(), estimate))
            self.save()
            print(
                "API", row["index"], self.phase, self.vendor, row["status"], flush=True
            )


def copy_cache(src, dest):
    initialize(dest)
    with sqlite3.connect(src) as a, sqlite3.connect(dest) as b:
        for table, definition in [
            ("extraction_cache", "key TEXT PRIMARY KEY, document TEXT NOT NULL"),
            (
                "partial_extraction_cache",
                "key TEXT PRIMARY KEY, document TEXT NOT NULL, pages TEXT NOT NULL",
            ),
        ]:
            b.execute(f"CREATE TABLE IF NOT EXISTS {table}({definition})")
            rows = a.execute(f"SELECT * FROM {table}").fetchall()
            marks = ",".join(
                "?" for _ in range(2 if table == "extraction_cache" else 3)
            )
            b.executemany(f"INSERT INTO {table} VALUES({marks})", rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--approved-live", action="store_true")
    if not parser.parse_args().approved_live:
        parser.error("Approval required")
    if (OUT / "state.json").exists() or (OUT / "persistent_ledger.json").exists():
        raise ValueError("Refusing an automatic rerun")
    frozen = json.loads(
        Path(
            "benchmark_results/release-readiness-offline/production_freeze.json"
        ).read_text()
    )
    assert all(
        hashlib.sha256(Path(p).read_bytes()).hexdigest() == h for p, h in frozen.items()
    )
    if not json.loads((OUT / "preflight.json").read_text())["available"]:
        raise ValueError("Model unavailable")
    load_local()
    os.environ.update(
        EMAIL_ENABLED="false",
        LLM_MODEL="openai/gpt-oss-20b",
        LLM_REASONING_EFFORT="low",
        LLM_MAX_INPUT_CHARS="8000",
        LLM_MAX_OUTPUT_TOKENS="1800",
        LLM_DOCUMENT_OUTPUT_TOKENS="2400",
        LLM_MAX_CALLS="6",
        LLM_TOTAL_SECONDS="1200",
        LLM_TOTAL_TOKENS="100000",
        LLM_MAX_COST_USD=".35",
        TAX_ANCHOR="gst",
    )
    root = Path("benchmarks/vendorguard_holdout_dataset")
    inputs = load_input_package(
        root,
        10,
        30,
        Path("benchmark_results/release-readiness-offline/development_inputs.json"),
    )
    challenges = json.loads((OUT / "challenge_inputs.json").read_text())
    companions = fixture_companions()
    state = dict(
        phases={},
        robustness={},
        reference_date="2026-12-28",
        policy="decision-5.0",
        prompt="semantic-3.3",
        extractor="layout-5.3.schema-7",
    )
    os.environ["LLM_ENABLED"] = "true"
    meter = Meter()

    def save():
        (OUT / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")

    for phase in ["deterministic", "cold", "warm"]:
        path = OUT / (phase + ".db")
        if phase == "warm":
            copy_cache(OUT / "cold.db", path)
        os.environ.update(
            DB_PATH=str(path),
            LLM_ENABLED="false" if phase == "deterministic" else "true",
            LLM_MAX_CALLS="0" if phase == "deterministic" else "6",
        )
        client = None if phase == "deterministic" else meter
        meter.phase = phase
        state["phases"][phase] = []
        save()
        for v in inputs:
            meter.vendor = v["vendor_id"]
            blocked = len(meter.blocked)
            record = process(v["vendor_id"], v["pdfs"], v["contact"], client)
            record["guard_blocks"] = meter.blocked[blocked:]
            # Persist final committed snapshot, not only review-stage extractions.
            with sqlite3.connect(path) as db:
                snap = json.loads(
                    db.execute(
                        "SELECT snapshot FROM runs WHERE run_id=?",
                        (record["outcome"]["run_id"],),
                    ).fetchone()[0]
                )
            record["snapshot"] = snap
            state["phases"][phase].append(record)
            save()
            print(phase, v["vendor_id"], record["outcome"]["status"], flush=True)
        if phase == "warm":
            continue
        state["robustness"][phase] = []
        for challenge in challenges:
            from vendorguard.parser import TYPES

            meter.vendor = challenge["document_id"]
            meter.phase = "cold" if phase == "cold" else phase
            pdfs = list(companions)
            pdfs[TYPES.index(challenge["slot"])] = (
                root / challenge["path"]
            ).read_bytes()
            challenge_path = OUT / (phase + "-" + challenge["document_id"] + ".db")
            os.environ["DB_PATH"] = str(challenge_path)
            contact = dict(
                contact_person="Synthetic benchmark",
                email="benchmark@synthetic.example",
                phone_number="9000000001",
                product_category="Synthetic services",
                correspondence_address="",
            )
            before = len(meter.blocked)
            r = process(challenge["document_id"], pdfs, contact, client)
            r["slot"] = challenge["slot"]
            r["guard_blocks"] = meter.blocked[before:]
            state["robustness"][phase].append(r)
            save()
            print(phase, challenge["document_id"], r["outcome"]["status"], flush=True)
    assert all(
        hashlib.sha256(Path(p).read_bytes()).hexdigest() == h for p, h in frozen.items()
    )
    state["freeze_verified_after"] = True
    save()


if __name__ == "__main__":
    main()
