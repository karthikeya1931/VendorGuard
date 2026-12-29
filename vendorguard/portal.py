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
from .execution import make_budget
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
    current = None
    old_form = {}
    parent = None
    if application_id:
        access.authorize(path, application_id, resume_token or "")
        with closing(connect(path)) as db:
            parent = db.execute(
                "SELECT latest_version FROM applications WHERE application_id=?",
                (application_id,),
            ).fetchone()[0]
        from .issues import latest, summary

        with closing(connect(path)) as db:
            current = latest(db, application_id)
        if current["status"] != "PENDING":
            raise ValueError(
                "Application is closed; ordinary correction is unavailable"
            )
        plan = summary(current["issues"])
        if not plan["documents"] and not plan["fields"]:
            raise ValueError("No vendor correction is requested")
        old_form, inherited = prior(path, application_id, parent)
        old_form = current["snapshot"]["form"]
        for i, kind in enumerate(TYPES):
            if (
                files[i] is not None
                and files[i] != inherited[i]
                and kind not in plan["documents"]
            ):
                raise ValueError("Replacement is not requested for " + kind)
    actual = [inherited[i] if data is None else data for i, data in enumerate(files)]
    settings = Settings()
    budget = make_budget()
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
    if current:
        from .issues import DOC_FIELDS

        retained = dict(old_form)
        for i, kind in enumerate(TYPES):
            if files[i] is not None and files[i] != inherited[i]:
                for field in DOC_FIELDS[kind]:
                    if field in values:
                        retained[field] = values[field]
        values = retained
    if "clarification" in contact:
        values["clarification"] = str(contact["clarification"]).strip()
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
        "based_on_run": current["run_id"] if current else None,
        "allowed_fields": sorted(
            set(plan["fields"])
            | set().union(*(DOC_FIELDS[k] for k in plan["documents"]))
        )
        if current
        else None,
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
    if app and details.get("based_on_run"):
        from .issues import latest

        with closing(connect(path)) as db:
            current = latest(db, app)
        if current["run_id"] != details["based_on_run"]:
            raise ValueError("Application review changed; reload and review again.")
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
            "SELECT run_id,version,status,submitted_utc,policy,snapshot,rules,message,technical_status FROM runs WHERE application_id=? ORDER BY rowid",
            (application_id,),
        ).fetchall()
        notices = db.execute(
            "SELECT version,message,channel,delivery_state,created_utc,run_id FROM notifications WHERE application_id=? ORDER BY rowid",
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
                    "technical_status",
                ),
                row,
            )
        )
        for row in runs
    ]
    for record in history:
        record["snapshot"] = json.loads(record["snapshot"])
        record["rules"] = json.loads(record["rules"])
        from .issues import derive, summary
        from .schemas import RuleResult, Issue

        with closing(connect(path)) as db:
            stored = db.execute(
                "SELECT issue_json FROM run_issues WHERE run_id=?", (record["run_id"],)
            ).fetchall()
        issues = (
            [Issue.model_validate_json(r[0]) for r in stored]
            if stored
            else derive(
                application_id,
                [RuleResult.model_validate(r) for r in record["rules"]],
                record["snapshot"],
            )
        )
        record["issues"] = [i.model_dump() for i in issues]
        record["actions"] = summary(issues, record["status"])
    return {
        "application_id": application_id,
        "history": history,
        "latest": history[-1],
        "notifications": [
            dict(
                zip(
                    (
                        "version",
                        "message",
                        "channel",
                        "delivery_state",
                        "created_utc",
                        "run_id",
                    ),
                    row,
                )
            )
            for row in notices
        ],
    }


def retry_verification(
    application_id: str,
    resume_token: str,
    *,
    submission_id: str,
    client=None,
    emit=lambda _: None,
):
    path = db_path()
    access.authorize(path, application_id, resume_token)
    from .issues import latest

    with closing(connect(path)) as db:
        current = latest(db, application_id)
    from .workflow import run

    return run(
        None,
        [None] * 3,
        emit,
        application_id=application_id,
        parent_version=current["version"],
        submission_id=submission_id,
        resume_token=resume_token,
        retry=True,
        client=client,
    )
