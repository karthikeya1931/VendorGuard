"""Read-only persisted dashboard. Every internal query checks the access code."""

import json
from collections import Counter
from contextlib import closing
from datetime import datetime
from statistics import median
from .access import procurement
from .database import initialize, connect
from .portal import db_path


def recover_resume(code: str, application_id: str) -> str:
    """Authenticated local procurement recovery for legacy/lost credentials."""
    if not procurement(code):
        raise PermissionError("Internal access code required")
    from .access import issue_existing

    return issue_existing(db_path(), application_id)


def dashboard(code: str) -> dict:
    if not procurement(code):
        raise PermissionError("Internal access code required")
    path = db_path()
    initialize(path)
    with closing(connect(path)) as db:
        apps = db.execute(
            "SELECT application_id,latest_version,status,created_utc FROM applications ORDER BY created_utc DESC"
        ).fetchall()
        records = db.execute(
            "SELECT run_id,application_id,version,status,submitted_utc,completed_utc,snapshot,rules,message,policy FROM runs ORDER BY rowid DESC"
        ).fetchall()
        previews = [
            json.loads(r[0])
            for r in db.execute("SELECT details_json FROM review_previews")
        ]
        technical = db.execute(
            "SELECT error_category,created_utc FROM technical_failures ORDER BY created_utc DESC"
        ).fetchall()
    histories = []
    docs = []
    for record in records:
        run = dict(
            zip(
                (
                    "run_id",
                    "application_id",
                    "version",
                    "status",
                    "submitted_utc",
                    "completed_utc",
                    "snapshot",
                    "rules",
                    "message",
                    "policy",
                ),
                record,
            )
        )
        run["snapshot"] = json.loads(run["snapshot"])
        run["rules"] = json.loads(run["rules"])
        try:
            run["duration_ms"] = (
                datetime.fromisoformat(run["completed_utc"])
                - datetime.fromisoformat(run["submitted_utc"])
            ).total_seconds() * 1000
        except ValueError:
            run["duration_ms"] = None
        docs.extend(
            d
            for d in run["snapshot"].get("documents", [])
            if not d.get("preview_reused")
        )
        histories.append(run)
    for preview in previews:
        docs.extend(preview["documents"])
    latest = {}
    for record in histories:
        latest.setdefault((record["application_id"], record["version"]), record)
    from .issues import latest as current_application, summary

    current = {}
    review_history = []
    with closing(connect(path)) as db:
        for app in apps:
            current[app[0]] = current_application(db, app[0])
        review_history = [
            json.loads(r[0])
            for r in db.execute(
                "SELECT details_json FROM review_actions ORDER BY rowid DESC"
            )
        ]
    counts = Counter(a[2] for a in apps)
    failures = Counter()
    summaries = []
    for app, version, status, stamp in apps:
        run = latest.get((app, version), {})
        issues = [
            r
            for r in run.get("rules", [])
            if r["result"] not in {"PASS", "NOT_APPLICABLE"}
        ]
        plan = summary(current[app]["issues"], status)
        risk = plan["human_review"]
        failures.update(r["rule_id"] for r in issues)
        summaries.append(
            {
                "application_id": app,
                "version": version,
                "status": status,
                "legal_name": run.get("snapshot", {})
                .get("form", {})
                .get("legal_name", ""),
                "review_type": "HIGH_RISK_MANUAL_REVIEW"
                if any(r["rule_id"] == "SHARED_BANK_ACCOUNT" for r in issues)
                else "INTERNAL_REVIEW"
                if risk
                else "VENDOR_CORRECTION"
                if status == "PENDING"
                else "",
                "created_utc": stamp,
                "resolution_categories": plan["categories"],
                "review_required": plan["human_review"],
                "run_id": current[app]["run_id"],
                "technical_status": current[app]["technical_status"],
            }
        )
    times = [r["duration_ms"] for r in histories if r["duration_ms"] is not None]
    tokens = [d["tokens"] for d in docs if d.get("tokens") is not None]
    calls = sum(d.get("llm_calls", 0) for d in docs)
    unknown = sum(
        max(0, d.get("llm_calls", 0) - (1 if d.get("tokens") is not None else 0))
        for d in docs
    )
    return {
        "total": len(apps),
        "counts": dict(counts),
        "run_count": len(histories),
        "approval_rate": counts["APPROVED"] / len(apps) if apps else None,
        "pending_corrections": sum(
            any(
                c in s["resolution_categories"]
                for c in ("AWAITING_VENDOR_DOCUMENTS", "AWAITING_VENDOR_DETAILS")
            )
            for s in summaries
        ),
        "high_risk": sum(
            s["review_type"] == "HIGH_RISK_MANUAL_REVIEW" for s in summaries
        ),
        "failures": dict(failures),
        "applications": summaries,
        "history": histories,
        "median_ms": median(times) if times else None,
        "latency_samples": len(times),
        "llm_calls": calls,
        "input_tokens": sum(t["prompt_tokens"] for t in tokens) if tokens else None,
        "output_tokens": sum(t["completion_tokens"] for t in tokens)
        if tokens
        else None,
        "calls_without_usage": unknown,
        "cache_hits": sum(d.get("cache_hit", False) for d in docs),
        "extraction_events": len(docs),
        "preview_count": len(previews),
        "technical_failures": technical,
        "review_queue": [
            s for s in summaries if s["status"] == "PENDING" and s["review_required"]
        ],
        "service_queue": [
            s
            for s in summaries
            if s["status"] == "PENDING"
            and "AWAITING_SYSTEM_RETRY" in s["resolution_categories"]
        ],
        "review_history": review_history,
    }
