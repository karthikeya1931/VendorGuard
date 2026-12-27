import json
import hashlib
import os
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from time import perf_counter
from uuid import uuid4
from collections.abc import Callable, Sequence
from .parser import TYPES
from .router import route
from .semantic import Settings, Client
from .schemas import Form, Outcome, Document
from .validators import (
    normalize,
    intake,
    structure,
    reconcile,
    decide,
    document_rule,
)

from .database import initialize, connect, prior, now
from .screening import screen
from .communication import compose

POLICY_VERSION = "decision-3.0"


def existing_submission(
    db: sqlite3.Connection, token: str | None, payload: str
) -> Outcome | None:
    """Replay the historical committed submission, not a fresh verification."""
    if token is None:
        return None
    row = db.execute(
        "SELECT payload_hash,outcome_json FROM submissions WHERE submission_id=?",
        (token,),
    ).fetchone()
    if not row:
        return None
    if row[0] != payload:
        raise ValueError(
            "Submission ID belongs to different content; start a new submission."
        )
    return Outcome.model_validate_json(row[1]).model_copy(update={"replayed": True})


def run(
    values: dict[str, str | None] | None,
    files: Sequence[bytes | None],
    emit: Callable[[str], None] = lambda _: None,
    today: date | None = None,
    *,
    client: Client | None = None,
    application_id: str | None = None,
    parent_version: int | None = None,
    submission_id: str | None = None,
) -> Outcome:
    """New submission or optimistic correction; explicit tokens guard retries.

    Omitted tokens mean a genuinely new application, preserving the original
    Python interface. UI callers always provide stable tokens. None PDF values
    in a correction inherit the parent bytes; empty bytes explicitly remove
    readable evidence and cannot approve.
    """
    start = perf_counter()
    submitted = now()
    run_id, app = uuid4().hex, application_id or uuid4().hex
    path = Path(os.getenv("DB_PATH", "data/vendor.db"))
    initialize(path)

    def event(label):
        emit(f"{(perf_counter() - start) * 1000:.1f} ms | {label}")

    try:
        return process(
            values,
            files,
            event,
            today or date.fromisoformat(submitted[:10]),
            client,
            app,
            application_id,
            parent_version,
            submission_id,
            path,
            run_id,
            submitted,
        )
    except sqlite3.Error as exc:
        try:
            with closing(connect(path)) as db, db:
                db.execute(
                    "INSERT INTO technical_failures VALUES(?,?,?,?,?)",
                    (uuid4().hex, run_id, application_id, type(exc).__name__, now()),
                )
        except sqlite3.Error:
            pass
        raise


def process(
    values,
    files,
    event,
    today,
    client,
    app,
    target,
    parent_version,
    token,
    path,
    run_id,
    submitted,
):
    if token is not None and (not isinstance(token, str) or not 1 <= len(token) <= 128):
        raise ValueError(
            "Submission ID must be a nonempty string of at most 128 characters"
        )
    if len(files) > 3:
        raise ValueError("Exactly three document roles are supported")
    if target and (type(parent_version) is not int or parent_version < 1):
        raise ValueError("Correction requires current parent version")
    if not target and parent_version is not None:
        raise ValueError("Parent version requires an application")
    inherited = [None] * 3
    old_form = {}
    if target:
        old_form, inherited = prior(path, app, parent_version)
    raw = Form.model_validate(old_form if values is None else values).model_dump()
    supplied = list(files) + [None] * (3 - len(files))
    actual = [
        inherited[i] if value is None else value for i, value in enumerate(supplied)
    ]
    if any(v is not None and not isinstance(v, bytes) for v in actual):
        raise ValueError("PDF inputs must be bytes")
    payload = hashlib.sha256(
        json.dumps(
            [
                target,
                parent_version,
                raw,
                [
                    hashlib.sha256(v).hexdigest() if v is not None else None
                    for v in actual
                ],
            ],
            sort_keys=True,
        ).encode()
    ).hexdigest()
    with closing(connect(path)) as db:
        replay = existing_submission(db, token, payload)
        if replay:
            event("Previously committed submission returned without new processing")
            return replay
        latest = db.execute(
            "SELECT latest_version FROM applications WHERE application_id=?", (app,)
        ).fetchone()
        if target and (not latest or latest[0] != parent_version):
            raise ValueError("Application changed; reload the latest version.")
    version = parent_version + 1 if target else 1
    f = {k: normalize(k, v) for k, v in raw.items()}
    checks = [intake(f)]
    event(f"Run {run_id} | application {app} | v{version} | Intake {checks[0].result}")
    documents, normalized = [], []
    settings = Settings()
    budget = [min(6, max(0, int(os.getenv("LLM_MAX_CALLS", "3"))))]
    max_bytes = min(10485760, int(os.getenv("MAX_PDF_BYTES", "5242880")))
    for i, kind in enumerate(TYPES):
        before = perf_counter()
        data = actual[i]
        if target and supplied[i] is None and data is None:
            doc = Document(
                error="Prior PDF unavailable; re-upload for current-policy extraction."
            )
        elif data is not None and len(data) > max_bytes:
            doc = Document(error="Missing or oversized PDF")
        else:
            doc = route(data or b"", kind, path, settings, client, budget)
        checks.append(document_rule(kind, doc))
        elapsed = (perf_counter() - before) * 1000
        documents.append(doc.model_dump() | {"duration_ms": elapsed, "expected": kind})
        normalized.append(
            {k: normalize(k, v) for k, v in doc.fields.items()}
            if doc.fields.get("document_type") == kind
            else {}
        )
        event(
            f"{kind} | {doc.method} | cache {'hit' if doc.cache_hit else 'miss'} | calls {doc.llm_calls} | {checks[-1].result} | {elapsed:.1f} ms"
        )
    checks.extend(structure(f, normalized, today))
    event("Structural checks complete")
    checks.extend(reconcile(f, normalized))
    event("Cross-document checks complete")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        replay = existing_submission(db, token, payload)
        if replay:
            return replay
        if target:
            latest = db.execute(
                "SELECT latest_version FROM applications WHERE application_id=?", (app,)
            ).fetchone()
            if not latest or latest[0] != parent_version:
                raise ValueError(
                    "Concurrent correction committed; reload latest version."
                )
        checks.extend(screen(db, f, app, checks))
        event("Current vendor master and fictional policy screening complete")
        status = decide(checks)
        previous = db.execute(
            """SELECT v.vendor_id FROM vendor_master v JOIN runs r ON r.run_id=v.run_id
                                 WHERE r.application_id=?""",
            (app,),
        ).fetchone()
        vendor = (
            (previous[0] if previous else uuid4().hex) if status == "APPROVED" else None
        )
        message, review, codes, actions = compose(status, checks, app, version, vendor)
        snapshot = {
            "form": raw,
            "normalized": f,
            "documents": documents,
            "normalized_documents": normalized,
        }
        outcome = Outcome(
            run_id=run_id,
            application_id=app,
            status=status,
            message=message,
            rules=checks,
            version=version,
            review_type=review,
            reason_codes=codes,
            vendor_id=vendor,
        )
        if not target:
            db.execute(
                "INSERT INTO applications VALUES(?,?,?,?)",
                (app, submitted, version, status),
            )
        db.execute(
            "INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                run_id,
                app,
                version,
                submitted,
                now(),
                POLICY_VERSION,
                "completed",
                status,
                json.dumps(snapshot),
                json.dumps([r.model_dump() for r in checks]),
                message,
            ),
        )
        db.execute(
            "INSERT INTO application_versions VALUES(?,?,?,?,?,?)",
            (app, version, parent_version, run_id, json.dumps(raw), submitted),
        )
        for i, kind in enumerate(TYPES):
            data = actual[i]
            retain = data if data is not None and len(data) <= max_bytes else None
            digest = hashlib.sha256(data).hexdigest() if data else ""
            db.execute(
                "INSERT INTO version_documents VALUES(?,?,?,?,?,?)",
                (app, version, kind, digest, retain, json.dumps(documents[i])),
            )
        db.execute(
            "INSERT INTO notifications VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                uuid4().hex,
                app,
                version,
                run_id,
                json.dumps(codes),
                json.dumps(actions),
                message,
                "in_app",
                "available",
                now(),
            ),
        )
        if status == "APPROVED":
            if previous:
                db.execute(
                    """UPDATE vendor_master SET run_id=?,legal_name=?,pan=?,gstin=?,account_number=?,ifsc=?
                              WHERE vendor_id=?""",
                    (
                        run_id,
                        raw["legal_name"],
                        f["pan"],
                        f["gstin"],
                        f["account_number"],
                        f["ifsc"],
                        vendor,
                    ),
                )
            else:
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
        db.execute(
            "UPDATE applications SET latest_version=?,status=? WHERE application_id=?",
            (version, status, app),
        )
        if token:
            db.execute(
                "INSERT INTO submissions VALUES(?,?,?,?)",
                (token, payload, outcome.model_dump_json(), run_id),
            )
        event("Decision evaluated; committing audit and notification")
    event("Committed")
    return outcome
