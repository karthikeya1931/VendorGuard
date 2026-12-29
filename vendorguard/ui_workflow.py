"""Read-only execution presentation. No timers, model calls or business decisions."""

from html import escape
from hashlib import sha256
import re
import streamlit as st

LABELS = (
    "Documents received",
    "Text extraction",
    "AI-assisted resolution",
    "Cross-document validation",
    "Vendor-master screening",
    "Final decision",
    "Notification & delivery",
)
STATES = {"pending", "active", "completed", "skipped", "failed"}


def initial():
    return [
        {"label": label, "state": "pending", "detail": "Not started"}
        for label in LABELS
    ]


def set_stage(rows, index, state, detail):
    if state not in STATES:
        raise ValueError("Unsupported workflow display state")
    rows[index] = {"label": LABELS[index], "state": state, "detail": detail}


def document_stages(documents):
    rows = initial()
    if not documents:
        return rows
    # Metadata reports attempted processing, not proof of document authenticity.
    readable = sum(bool(d.get("fields")) for d in documents)
    received = sum(
        bool(d.get("digest")) and d["digest"] != sha256(b"").hexdigest()
        for d in documents
    )
    set_stage(
        rows,
        0,
        "completed" if received == len(documents) else "failed",
        "Documents received"
        if received == len(documents)
        else "Receipt information incomplete",
    )
    set_stage(
        rows,
        1,
        "completed" if readable == len(documents) else "failed",
        "Document text processed"
        if readable == len(documents)
        else "Some documents need attention",
    )
    calls = sum(d.get("llm_calls", 0) for d in documents)
    if calls:
        errors = any(d.get("error") and d.get("llm_calls", 0) for d in documents)
        set_stage(
            rows,
            2,
            "failed" if errors else "completed",
            "Some fields remain unresolved" if errors else "AI extraction attempted",
        )
    else:
        set_stage(rows, 2, "skipped", "No new AI request")
    return rows


def event_update(rows, event):
    """Map only known emitted events. Never show raw logs or infer elapsed work."""
    payload = event.split(" | ", 1)[-1]
    if payload == "Structural checks complete":
        set_stage(rows, 3, "active", "Comparing document information")
    elif payload == "Cross-document checks complete":
        set_stage(rows, 3, "completed", "Checks evaluated")
        set_stage(rows, 4, "active", "Checking current vendor records")
    elif payload == "Current vendor master and fictional policy screening complete":
        set_stage(rows, 4, "completed", "Screening evaluated")
        set_stage(rows, 5, "active", "Saving the decision")
    elif payload == "Decision evaluated; committing audit and notification":
        set_stage(rows, 5, "active", "Waiting for database commit")
    elif payload == "Committed":
        set_stage(rows, 5, "completed", "Decision committed")
        set_stage(rows, 6, "active", "In-app notification saved; checking email")
    elif payload == "Previously committed submission returned without new processing":
        set_stage(rows, 5, "completed", "Existing committed result reused")
    elif "API attempts " in event:
        found = re.search(r"API attempts (\d+)", event)
        if found and int(found[1]):
            set_stage(rows, 2, "completed", "AI extraction attempted")


def persisted(documents, rules, mail=None, notification=False):
    rows = document_stages(documents)
    stages = {r["stage"] for r in rules}
    if stages & {"Compare", "Cross-document"}:
        set_stage(rows, 3, "completed", "Checks evaluated; see application status")
    screened = [r for r in rules if r["stage"] == "Screen"]
    if screened:
        unable = any(r["result"] == "UNABLE_TO_VERIFY" for r in screened)
        set_stage(
            rows,
            4,
            "failed" if unable else "completed",
            "Could not complete every check" if unable else "Screening evaluated",
        )
    set_stage(rows, 5, "completed", "Decision committed")
    if notification:
        labels = {
            "accepted": ("completed", "SMTP accepted; inbox unconfirmed"),
            "failed": ("failed", "In-app saved; email unavailable"),
            "unknown": ("pending", "In-app saved; delivery unconfirmed"),
            "sending": ("pending", "In-app saved; delivery unconfirmed"),
            "pending": ("pending", "In-app saved; email pending"),
            "not_configured": ("completed", "In-app saved; email disabled"),
            "demo_address": ("completed", "In-app saved; sample email skipped"),
        }
        state, detail = labels.get(
            (mail or {}).get("status"), ("completed", "In-app notification saved")
        )
        set_stage(rows, 6, state, detail)
    return rows


def workflow_html(rows):
    cards = []
    for row in rows:
        if row["state"] not in STATES or row["label"] not in LABELS:
            raise ValueError("Unsupported workflow presentation")
        cards.append(
            f'<div class="vg-step {row["state"]}"><span class="vg-state">'
            f"{escape(row['state'])}</span><strong>{escape(row['label'])}</strong>"
            f"<small>{escape(row['detail'])}</small></div>"
        )
    return (
        '<div class="vg-workflow" aria-label="Actual processing stages">'
        + "".join(cards)
        + "</div>"
    )


def render(rows):
    # Callers supply controlled stage descriptions, never PDF/vendor text.
    st.html(workflow_html(rows))
