"""Streamlit views. Data access stays in authorized domain functions."""

import hashlib
import os
import re
import sqlite3
import time
from uuid import uuid4
import streamlit as st
from pydantic import ValidationError
from . import portal
from .access import procurement
from .contact import validate
from .parser import TYPES
from .review import COMPANY_TYPES, provenance
from .reporting import dashboard, recover_resume
from .schemas import Form

CONTACT = (
    "contact_person",
    "email",
    "phone_number",
    "product_category",
    "correspondence_address",
)
LABELS = {
    "contact_person": "Contact person",
    "email": "Business email",
    "phone_number": "Contact/mobile number",
    "product_category": "Product/service category",
    "correspondence_address": "Correspondence address (optional)",
}
ERRORS = (ValueError, PermissionError, sqlite3.Error, OSError, ValidationError)


def masked(value):
    if isinstance(value, str):
        return re.sub(r"(?<!\d)\d{8,18}(?!\d)", lambda m: "••••" + m[0][-4:], value)
    if isinstance(value, list):
        return [masked(v) for v in value]
    if isinstance(value, dict):
        return {k: masked(v) for k, v in value.items()}
    return value


def source_label(value):
    names = {
        "gst_certificate": "GST certificate",
        "pan_document": "PAN document",
        "bank_verification": "Bank document",
        "vendor_declared": "Vendor declared",
        "vendor_corrected": "Manually corrected",
    }
    if value == "gst_certificate.gstin.embedded_pan":
        return "GST certificate · PAN embedded in GSTIN"
    parts = value.split(".", 1)
    return names.get(parts[0], parts[0]) + (
        " · " + parts[1].replace("_", " ") if len(parts) > 1 else ""
    )


def result(outcome, token):
    display = (
        st.success
        if outcome.status == "APPROVED"
        else st.error
        if outcome.status == "REJECTED"
        else st.warning
    )
    display(outcome.status)
    st.subheader("Your application reference")
    st.code(outcome.application_id, language=None)
    st.caption(f"Version {outcome.version} · Verification {outcome.run_id}")
    st.caption(
        "Save both the reference and private resume token to track this application."
    )
    with st.expander("Private resume token — keep this safe"):
        st.code(token, language=None)
        st.caption(
            "Anyone with this token and reference can view this synthetic application."
        )
    if outcome.replayed:
        st.info(
            "Showing the previously committed submission; no duplicate was created."
        )
    if outcome.review_type:
        st.caption(outcome.review_type)
    st.markdown(outcome.message)
    from .email_delivery import delivery

    try:
        mail = delivery(portal.db_path(), outcome.run_id)
        labels = {
            "accepted": "Your application email was accepted by the mail server. Inbox delivery is not yet confirmed.",
            "not_configured": "Email is not configured yet. Save the reference and private token shown above.",
            "demo_address": "The sample email address cannot receive mail. Use an address you control for a real email test.",
            "failed": "Email could not be sent. Your application result is saved; keep its reference and token.",
            "unknown": "Email delivery is uncertain. No automatic resend will occur.",
            "sending": "Email delivery is in progress or its outcome is uncertain. No automatic resend will occur.",
            "pending": "Application email is queued.",
            "not_requested": "No email was requested for this older submission.",
        }
        st.info(labels.get(mail["status"], "Email status unavailable."))
    except sqlite3.Error:
        st.info(
            "Email status is unavailable. Your committed application reference remains valid."
        )
    st.dataframe(
        masked([r.model_dump() for r in outcome.rules]),
        hide_index=True,
        width="stretch",
    )


def history_view(package):
    latest = package["latest"]
    st.subheader("Current status: " + latest["status"])
    st.code(latest["run_id"], language=None)
    st.caption(f"Version {latest['version']} · UTC {latest['submitted_utc']}")
    st.markdown(latest["message"])
    with st.expander("Unresolved controls", expanded=latest["status"] == "PENDING"):
        issues = [
            r for r in latest["rules"] if r["result"] not in {"PASS", "NOT_APPLICABLE"}
        ]
        if issues:
            st.dataframe(masked(issues), hide_index=True, width="stretch")
        else:
            st.caption("No unresolved controls in this version.")
    st.subheader("Notification inbox")
    st.caption(
        "Saved in-app messages. Email acceptance is shown separately; it does not guarantee inbox delivery."
    )
    if not package["notifications"]:
        st.info("No persisted messages for this legacy application.")
    for notice in reversed(package["notifications"]):
        with st.expander(f"Version {notice['version']} · {notice['created_utc']} UTC"):
            st.markdown(notice["message"])
            st.caption(f"{notice['channel']} · {notice['delivery_state']}")
            record = next(
                (r for r in package["history"] if r["version"] == notice["version"]),
                None,
            )
            if record:
                from .email_delivery import delivery

                try:
                    mail = delivery(portal.db_path(), record["run_id"])
                    st.caption("Email: " + mail["status"].replace("_", " "))
                except sqlite3.Error:
                    st.caption("Email status unavailable")
    st.subheader("Version history")
    for record in reversed(package["history"]):
        with st.expander(f"Version {record['version']} — {record['status']}"):
            st.caption("Decision policy: " + record["policy"])
            st.dataframe(masked(record["rules"]), hide_index=True, width="stretch")
            snapshot = record["snapshot"]
            st.json(
                masked(
                    {
                        "confirmed_values": snapshot.get("form", {}),
                        "field_origins": snapshot.get("field_origins", {}),
                        "vendor_corrections": snapshot.get("vendor_corrections", {}),
                        "document_evidence": snapshot.get("documents", []),
                    }
                )
            )


def tracking():
    with st.form("resume"):
        reference = st.text_input(
            "Application reference", key="resume_reference", max_chars=128
        )
        token = st.text_input(
            "Private resume token", type="password", key="resume_secret", max_chars=256
        )
        open_clicked = st.form_submit_button("Open application")
    if open_clicked:
        st.session_state.pop("authorized_application", None)
        st.session_state.pop("active_draft", None)
        st.session_state.pop("correction", None)
        attempts, until = st.session_state.get("resume_attempts", (0, 0))
        if time.monotonic() < until:
            st.error("Too many unsuccessful attempts. Try again in a minute.")
        else:
            try:
                portal.retrieve(reference.strip(), token.strip())
            except ERRORS:
                attempts += 1
                st.session_state["resume_attempts"] = (
                    attempts,
                    time.monotonic() + 60 if attempts >= 5 else 0,
                )
                st.error("Application reference or resume token is invalid.")
            else:
                st.session_state["authorized_application"] = (
                    reference.strip(),
                    token.strip(),
                )
                st.session_state["resume_attempts"] = (0, 0)
    authorized = st.session_state.get("authorized_application")
    if not authorized:
        return None
    try:
        package = portal.retrieve(*authorized)
    except ERRORS:
        st.error("Application is unavailable. Re-enter its reference and token.")
        return None
    history_view(package)
    last = st.session_state.get("last_vendor_result")
    if (
        last
        and last[0].application_id == authorized[0]
        and last[0].version == package["latest"]["version"]
        and package["latest"]["status"] != "PENDING"
    ):
        result(last[0], last[1])
    if package["latest"]["status"] == "PENDING":
        if st.button("Prepare a corrected submission"):
            st.session_state.pop("active_draft", None)
            st.session_state["correction"] = authorized
            for key in CONTACT:
                st.session_state["contact_" + key] = (
                    package["latest"]["snapshot"]["form"].get(key) or ""
                )
            st.session_state["upload_generation"] = uuid4().hex
        if st.session_state.get("correction") == authorized:
            return authorized
    return None


def intake(target=None):
    st.subheader("1 · Contact details and documents")
    if target:
        st.info(
            "Only replace documents that need correction. Unchanged PDFs will be retained."
        )
    contact = {}
    frozen = bool(st.session_state.get("active_draft", {}).get("outcome"))
    sample = None
    if not target and os.getenv("DEMO_MODE", "true").lower() == "true":
        from . import samples

        available = samples.options()
        if available:
            source = st.radio(
                "Document source",
                ["Upload PDFs", "Synthetic samples"],
                key="document_source",
                disabled=frozen,
            )
            if source == "Synthetic samples":
                index = st.selectbox(
                    "Synthetic vendor",
                    list(range(len(available))),
                    format_func=lambda i: available[i]["label"],
                    disabled=frozen,
                )
                sample = available[index]
                if st.button("Fill sample contact details", disabled=frozen):
                    for key in CONTACT:
                        st.session_state["contact_" + key] = (
                            sample["contact"].get(key) or ""
                        )
                st.caption(
                    "Demo convenience only. Enter a fictional mobile number; actual PDF extraction and all verification rules still run."
                )
    cols = st.columns(2)
    for i, key in enumerate(CONTACT):
        st.session_state.setdefault(
            "contact_" + key,
            st.session_state.get("active_draft", {}).get("form", {}).get(key) or "",
        )
        contact[key] = cols[i % 2].text_input(
            LABELS[key], key="contact_" + key, max_chars=500, disabled=frozen
        )
    _, issues = validate(contact)
    for key in ("email", "phone_number"):
        if contact[key] and key in issues:
            st.error(LABELS[key] + ": " + issues[key])
    generation = st.session_state.setdefault("upload_generation", uuid4().hex)
    files = []
    if sample is not None:
        try:
            files = samples.documents(sample)
        except (ValueError, OSError):
            st.error("Sample PDFs are unavailable. Use your own synthetic uploads.")
            files = [None] * 3
    for col, kind, title in (
        []
        if sample is not None
        else zip(
            st.columns(3),
            TYPES,
            ("GST certificate", "Company PAN", "Bank verification"),
        )
    ):
        upload = col.file_uploader(
            title + (" — replacement if needed" if target else ""),
            type=["pdf"],
            key="upload_" + kind + "_" + generation,
            disabled=frozen,
        )
        files.append(upload.getvalue() if upload else None)
    draft = st.session_state.get("active_draft")
    if (
        draft
        and not frozen
        and draft.get("upload_hashes")
        != [hashlib.sha256(p).hexdigest() if p is not None else None for p in files]
    ):
        st.session_state.pop("active_draft", None)
        st.info(
            "Your uploads changed. Extract and review them again before verification."
        )
    st.caption("Text-readable synthetic PDFs only · up to 5 MiB / 5 pages by default.")
    if os.getenv("LLM_ENABLED", "false").lower() == "true":
        st.caption(
            "Unclear document fields may be processed by Groq using bounded document excerpts."
        )
    if st.button("Extract documents", type="primary"):
        if issues:
            for key, message in issues.items():
                st.error(LABELS[key] + ": " + message)
        else:
            st.session_state.pop("active_draft", None)
            with st.status("Extracting document information", expanded=True) as status:
                try:
                    draft = portal.prepare(
                        contact,
                        files,
                        application_id=target[0] if target else None,
                        resume_token=target[1] if target else None,
                        emit=st.write,
                    )
                except ERRORS:
                    status.update(label="Extraction could not complete", state="error")
                    st.error(
                        "No verification was committed. Check file limits, contact details and database access, then retry."
                    )
                else:
                    st.session_state["active_draft"] = draft
                    status.update(
                        label="Extraction completed — review required", state="complete"
                    )
    return contact


def review_view(contact):
    draft = st.session_state.get("active_draft")
    if not draft:
        return
    st.subheader("2 · Review and confirm")
    st.caption(
        "These facts came from your documents. Confirming them is an attestation, not a second independent source."
    )
    frozen = draft.get("outcome") is not None
    values = dict(draft["form"])
    values.update(contact)
    identity = [k for k in Form.model_fields if k not in CONTACT]
    with st.expander("Review or correct extracted fields", expanded=True):
        cols = st.columns(2)
        for i, key in enumerate(identity):
            widget = "review_" + draft["preview_token"] + "_" + key
            initial = values.get(key) or ""
            if key == "entity_type":
                options = ["", *COMPANY_TYPES]
                values[key] = cols[i % 2].selectbox(
                    "Company type",
                    options,
                    index=options.index(initial) if initial in options else 0,
                    key=widget,
                    disabled=frozen,
                    format_func=lambda x: x or "Unable to determine — needs correction",
                )
            else:
                values[key] = cols[i % 2].text_input(
                    key.replace("_", " ").capitalize(),
                    value=initial,
                    key=widget,
                    max_chars=500,
                    disabled=frozen,
                    type="password" if key == "account_number" else "default",
                )
    origins, corrections = provenance(values, draft["documents"])
    st.dataframe(
        masked(
            [
                {
                    "Field": key.replace("_", " "),
                    "Reviewed value": values.get(key),
                    "Source": source_label(origins.get(key, "vendor_declared")),
                }
                for key in identity
            ]
        ),
        hide_index=True,
        width="stretch",
    )
    if corrections:
        st.info(
            "Your manual corrections will be stored separately from the original document evidence."
        )
    with st.expander("Original document evidence and extraction methods"):
        st.json(masked(draft["documents"]))
    confirm = st.checkbox(
        "I have reviewed and confirm the information above",
        key="confirm_" + draft["preview_token"],
        disabled=frozen,
    )
    if st.button("Confirm and verify", type="primary"):
        _, errors = validate(values)
        if not confirm:
            st.error("Please review and confirm the information before verification.")
        elif errors:
            for key, message in errors.items():
                st.error(LABELS[key] + ": " + message)
        else:
            progress = st.progress(0.0)
            events = []
            with st.status("Verifying your application", expanded=True) as status:

                def update(line):
                    events.append(line)
                    st.write(line)
                    # Only the returned committed outcome can reach 100%.
                    progress.progress(min(0.95, len(events) * 0.09))

                try:
                    from .workflow import run

                    outcome = run(
                        values,
                        draft["files"],
                        update,
                        application_id=draft["application_id"],
                        parent_version=draft["parent_version"],
                        submission_id=draft["submission_id"],
                        portal_review={
                            "preview_token": draft["preview_token"],
                            "resume_token": draft["resume_token"],
                            "confirmed": True,
                        },
                    )
                except ERRORS:
                    status.update(
                        label="Technical failure — no completed decision returned",
                        state="error",
                    )
                    st.error(
                        "Verification could not complete. Retry unchanged to recover a committed submission, or reopen the latest application version."
                    )
                else:
                    progress.progress(1.0)
                    status.update(
                        label="Verification committed: " + outcome.status,
                        state="complete",
                    )
                    draft["outcome"] = outcome
                    st.session_state["last_vendor_result"] = (
                        outcome,
                        draft["resume_token"],
                    )
                    if draft["application_id"]:
                        st.rerun()
    if draft.get("outcome"):
        result(draft["outcome"], draft["resume_token"])


def vendor():
    journey = st.radio(
        "Choose your journey",
        ["New application", "Track or correct existing application"],
        key="journey",
    )
    previous = st.session_state.get("previous_journey")
    if previous is not None and previous != journey:
        st.session_state.pop("active_draft", None)
        st.session_state.pop("correction", None)
    st.session_state["previous_journey"] = journey
    if journey == "New application":
        if st.button("Start another application"):
            st.session_state.pop("active_draft", None)
            st.session_state["upload_generation"] = uuid4().hex
        contact = intake()
        review_view(contact)
    else:
        target = tracking()
        if target:
            contact = intake(target)
            review_view(contact)


def internal():
    st.header("Procurement dashboard")
    code = st.text_input(
        "Internal access code", type="password", key="procurement_code", max_chars=256
    )
    if not procurement(code):
        st.info(
            "Enter the configured internal access code. Set PROCUREMENT_ACCESS_CODE locally to enable this view."
        )
        return
    try:
        data = dashboard(code)
    except ERRORS:
        st.error("Could not read dashboard data.")
        return
    cols = st.columns(4)
    cols[0].metric("Unique applications", data["total"])
    for col, status in zip(cols[1:], ("APPROVED", "PENDING", "REJECTED")):
        col.metric(status.title(), data["counts"].get(status, 0))
    st.caption(
        "Counts and approval rate use each application's latest version. Verification runs are counted separately."
    )
    cols = st.columns(4)
    cols[0].metric(
        "Approval rate",
        f"{data['approval_rate']:.1%}"
        if data["approval_rate"] is not None
        else "No data",
    )
    cols[1].metric("Verification runs", data["run_count"])
    cols[2].metric("Pending corrections", data["pending_corrections"])
    cols[3].metric("High-risk manual review", data["high_risk"])
    cols = st.columns(4)
    cols[0].metric(
        "Median processing",
        f"{data['median_ms']:.1f} ms" if data["median_ms"] is not None else "No data",
    )
    cols[1].metric("Actual LLM attempts", data["llm_calls"])
    cols[2].metric("Extraction cache hits", data["cache_hits"])
    cols[3].metric("Extraction previews", data["preview_count"])
    st.caption(
        f"Latency: {data['latency_samples']} committed runs; server submission to audit insertion, excluding commit and review time."
    )
    st.write(
        {
            "Known input tokens": data["input_tokens"],
            "Known output tokens": data["output_tokens"],
            "Attempts without usage": data["calls_without_usage"],
            "Extraction events": data["extraction_events"],
        }
    )
    st.caption(
        "Preview and final-processing telemetry are counted once. Missing token usage is unknown; spend is not estimated."
    )
    st.subheader("Current issue categories")
    if data["failures"]:
        st.bar_chart(
            [
                {"Rule": key, "Applications": value}
                for key, value in data["failures"].items()
            ],
            x="Rule",
            y="Applications",
        )
    else:
        st.info("No current validation issues.")
    query = st.text_input(
        "Search application reference or legal name", key="internal_search"
    )
    status_filter = st.selectbox(
        "Status filter", ["All", "APPROVED", "PENDING", "REJECTED"]
    )
    visible = [
        a
        for a in data["applications"]
        if (status_filter == "All" or a["status"] == status_filter)
        and (
            not query
            or query.casefold()
            in (a["application_id"] + " " + a["legal_name"]).casefold()
        )
    ]
    if not visible:
        st.info("No matching applications.")
    else:
        st.dataframe(visible, hide_index=True, width="stretch")
        selected = st.selectbox(
            "Application history", [a["application_id"] for a in visible]
        )
        with st.expander("Resume-token recovery for this application"):
            st.caption(
                "Trusted procurement action. Issuing a new token revokes the previous one; no email is sent."
            )
            rotate = st.checkbox(
                "I intend to issue a new private resume token", key="rotate_resume"
            )
            if st.button("Issue new resume token", disabled=not rotate):
                st.session_state["recovered_resume"] = (
                    selected,
                    recover_resume(code, selected),
                )
            recovered = st.session_state.get("recovered_resume")
            if recovered and recovered[0] == selected:
                st.code(recovered[1], language=None)
        records = [r for r in data["history"] if r["application_id"] == selected]
        st.dataframe(
            [
                {
                    k: v
                    for k, v in r.items()
                    if k not in {"snapshot", "rules", "message"}
                }
                for r in records
            ],
            hide_index=True,
            width="stretch",
        )
        for record in records:
            with st.expander(f"Version {record['version']} · {record['status']}"):
                st.markdown(record["message"])
                st.dataframe(masked(record["rules"]), hide_index=True, width="stretch")
                st.json(masked(record["snapshot"]))
    with st.expander("Sanitized technical failures"):
        st.write(data["technical_failures"] or "No recorded technical failures.")
