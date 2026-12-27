"""Document-first review API. Credentials and raw PDFs never enter telemetry."""

import hashlib
import json
import os
from contextlib import closing
from pathlib import Path
from time import perf_counter
from uuid import uuid4
from . import access
from .contact import validate
from .database import initialize, connect, prior, now
from .parser import TYPES
from .router import route, configuration
from .semantic import Settings, Client
from .review import prefill
from .schemas import Form


def db_path() -> Path:
    return Path(os.getenv("DB_PATH", "data/vendor.db"))


def prepare(
    contact: dict,
    files: list[bytes | None],
    *,
    application_id: str | None = None,
    resume_token: str | None = None,
    client: Client | None = None,
    emit=lambda _: None,
) -> dict:
    clean, errors = validate(contact)
    if errors:
        raise ValueError("; ".join(f"{key}: {value}" for key, value in errors.items()))
    if len(files) != 3:
        raise ValueError("Provide three document slots")
    path = db_path()
    initialize(path)
    inherited = [None] * 3
    parent = None
    if application_id:
        access.authorize(path, application_id, resume_token or "")
        with closing(connect(path)) as db:
            parent = db.execute(
                "SELECT latest_version FROM applications WHERE application_id=?",
                (application_id,),
            ).fetchone()[0]
        _, inherited = prior(path, application_id, parent)
    actual = [inherited[i] if data is None else data for i, data in enumerate(files)]
    settings = Settings()
    budget = [min(6, max(0, int(os.getenv("LLM_MAX_CALLS", "3"))))]
    documents = []
    start = perf_counter()
    for data, kind in zip(actual, TYPES):
        before = perf_counter()
        doc = route(data or b"", kind, path, settings, client, budget)
        documents.append(
            doc.model_dump()
            | {"duration_ms": (perf_counter() - before) * 1000, "expected": kind}
        )
        emit(
            f"{kind}: {doc.method}; cache {'hit' if doc.cache_hit else 'miss'}; API attempts {doc.llm_calls}; "
            + (doc.error or "extracted")
        )
    values, origins = prefill(documents)
    form = Form.model_validate(values | clean).model_dump()
    preview_token = access.new_token()
    details = {
        "application_id": application_id,
        "parent_version": parent,
        "documents": documents,
        "form": form,
        "origins": origins,
        "duration_ms": (perf_counter() - start) * 1000,
        "hashes": [
            hashlib.sha256(p).hexdigest() if p is not None else None for p in actual
        ],
        "extraction_config": configuration(settings, client),
    }
    with closing(connect(path)) as db, db:
        db.execute(
            "INSERT INTO review_previews VALUES(?,?,?,NULL)",
            (access.digest(preview_token), now(), json.dumps(details)),
        )
    return details | {
        "upload_hashes": [
            hashlib.sha256(p).hexdigest() if p is not None else None for p in files
        ],
        "preview_token": preview_token,
        "resume_token": resume_token or access.new_token(),
        "submission_id": uuid4().hex,
        "files": actual,
    }


def checked_preview(
    path: Path,
    review: dict,
    files: list,
    app: str | None,
    parent: int | None,
    client: Client | None,
) -> dict:
    if review.get("confirmed") is not True:
        raise ValueError("Confirm the reviewed document facts before verification.")
    token = review.get("resume_token", "")
    if not isinstance(token, str) or len(token) < 32:
        raise PermissionError("Invalid resume credential")
    if app:
        access.authorize(path, app, token)
    with closing(connect(path)) as db:
        row = db.execute(
            "SELECT details_json,run_id FROM review_previews WHERE preview_hash=?",
            (access.digest(review.get("preview_token", "")),),
        ).fetchone()
    if not row:
        raise PermissionError("Review expired or invalid; extract documents again")
    details = json.loads(row[0])
    hashes = [hashlib.sha256(p).hexdigest() if p is not None else None for p in files]
    if (
        details["application_id"] != app
        or details["parent_version"] != parent
        or details["hashes"] != hashes
    ):
        raise ValueError("Documents or application changed; extract and review again.")
    if details["extraction_config"] != configuration(Settings(), client):
        raise ValueError("Extraction settings changed; extract and review again.")
    return details | {"linked_run": row[1]}


def submit(draft: dict, values: dict, confirmed: bool, *, client: Client | None = None):
    from .workflow import run

    return run(
        values,
        draft["files"],
        client=client,
        application_id=draft["application_id"],
        parent_version=draft["parent_version"],
        submission_id=draft["submission_id"],
        portal_review={
            "preview_token": draft["preview_token"],
            "resume_token": draft["resume_token"],
            "confirmed": confirmed,
        },
    )


def retrieve(application_id: str, resume_token: str) -> dict:
    path = db_path()
    access.authorize(path, application_id, resume_token)
    with closing(connect(path)) as db:
        runs = db.execute(
            "SELECT run_id,version,status,submitted_utc,policy,snapshot,rules,message FROM runs WHERE application_id=? ORDER BY version",
            (application_id,),
        ).fetchall()
        notices = db.execute(
            "SELECT version,message,channel,delivery_state,created_utc FROM notifications WHERE application_id=? ORDER BY version",
            (application_id,),
        ).fetchall()
    history = [
        dict(
            zip(
                (
                    "run_id",
                    "version",
                    "status",
                    "submitted_utc",
                    "policy",
                    "snapshot",
                    "rules",
                    "message",
                ),
                row,
            )
        )
        for row in runs
    ]
    for record in history:
        record["snapshot"] = json.loads(record["snapshot"])
        record["rules"] = json.loads(record["rules"])
    return {
        "history": history,
        "latest": history[-1],
        "notifications": [
            dict(
                zip(
                    ("version", "message", "channel", "delivery_state", "created_utc"),
                    row,
                )
            )
            for row in notices
        ],
    }
