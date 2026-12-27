import json
import os
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime
from pathlib import Path
from time import perf_counter
from uuid import uuid4
from collections.abc import Callable, Sequence
from .parser import TYPES
from .router import route
from .semantic import Settings, Client
from .schemas import Form, Outcome
from .validators import (
    normalize,
    rule,
    intake,
    structure,
    reconcile,
    decide,
    document_rule,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
 run_id TEXT PRIMARY KEY, application_id TEXT NOT NULL, version INTEGER NOT NULL,
 submitted_utc TEXT NOT NULL, completed_utc TEXT NOT NULL, policy TEXT NOT NULL,
 technical_status TEXT NOT NULL,status TEXT NOT NULL, snapshot TEXT NOT NULL,
 rules TEXT NOT NULL,message TEXT NOT NULL, UNIQUE(application_id,version));
CREATE TABLE IF NOT EXISTS vendor_master(
 vendor_id TEXT PRIMARY KEY,run_id TEXT UNIQUE REFERENCES runs(run_id),
 legal_name TEXT NOT NULL,pan TEXT NOT NULL,gstin TEXT NOT NULL UNIQUE,
 account_number TEXT NOT NULL,ifsc TEXT NOT NULL);
"""


def run(
    values: dict[str, str | None],
    files: Sequence[bytes],
    emit: Callable[[str], None] = lambda _: None,
    today: date | None = None,
    *,
    client: Client | None = None,
) -> Outcome:
    start = perf_counter()
    submitted = datetime.now(UTC)
    run_id, app_id = uuid4().hex, uuid4().hex

    def event(label: str) -> None:
        emit(f"{(perf_counter() - start) * 1000:.1f} ms | {label}")

    raw = Form.model_validate(values).model_dump()
    f = {k: normalize(k, v) for k, v in raw.items()}
    checks = [intake(f)]
    event(f"Run {run_id} · v1 · Intake {checks[0].result}")
    documents = []
    normalized = []
    path = Path(os.getenv("DB_PATH", "data/vendor.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    settings = Settings()
    budget = [min(6, max(0, int(os.getenv("LLM_MAX_CALLS", "3"))))]
    for i, kind in enumerate(TYPES):
        before = perf_counter()
        doc = route(
            files[i] if i < len(files) else b"", kind, path, settings, client, budget
        )
        elapsed = (perf_counter() - before) * 1000
        check = document_rule(kind, doc)
        checks.append(check)
        documents.append(doc.model_dump() | {"duration_ms": elapsed, "expected": kind})
        normalized.append(
            {k: normalize(k, v) for k, v in doc.fields.items()}
            if doc.fields.get("document_type") == kind
            else {}
        )
        event(
            f"{kind} · {doc.method} · cache {'hit' if doc.cache_hit else 'miss'} · LLM calls {doc.llm_calls} · {check.result} · {elapsed:.1f} ms"
        )
    checks.extend(structure(f, normalized, today or submitted.date()))
    event("Structural checks complete")
    checks.extend(reconcile(f, normalized))
    event("Cross-document checks complete")
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        hit = db.execute(
            "SELECT 1 FROM vendor_master WHERE gstin=? OR pan=? OR (account_number=? AND ifsc=?) LIMIT 1",
            (f["gstin"], f["pan"], f["account_number"], f["ifsc"]),
        ).fetchone()
        known = all(f[k] for k in ("gstin", "pan", "account_number", "ifsc"))
        checks.append(
            rule(
                "MASTER",
                "Screen",
                not hit if known else None,
                "Existing identity or bank details require review"
                if hit
                else "Master uniqueness",
                risk=bool(hit),
            )
        )
        event("Master screening complete")
        status = decide(checks)
        event("Policy evaluated; saving audit")
        vendor = uuid4().hex
        message = (
            f"Offline checks passed. Vendor reference: {vendor}"
            if status == "APPROVED"
            else "Internal review required."
            if hit
            else "Correct the flagged items and submit again with readable, labelled PDFs."
        )
        snapshot = {
            "form": raw,
            "normalized": f,
            "documents": documents,
            "normalized_documents": normalized,
        }
        db.execute(
            "INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                run_id,
                app_id,
                1,
                submitted.isoformat(),
                datetime.now(UTC).isoformat(),
                "m1.1",
                "completed",
                status,
                json.dumps(snapshot),
                json.dumps([r.model_dump() for r in checks]),
                message,
            ),
        )
        if status == "APPROVED":
            db.execute(
                "INSERT INTO vendor_master VALUES(?,?,?,?,?,?,?)",
                (
                    vendor,
                    run_id,
                    raw["legal_name"],
                    f["pan"],
                    f["gstin"],
                    f["account_number"],
                    f["ifsc"],
                ),
            )
    event("Audit committed")
    return Outcome(
        run_id=run_id,
        application_id=app_id,
        status=status,
        message=message,
        rules=checks,
    )
