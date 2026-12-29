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


def status_panel(status, issues):
    from .presentation import status_view

    view = status_view(status, issues)
    icons = {
        "success": "\u2705",
        "warning": "\u26a0",
        "error": "\u26d4",
        "info": "\U0001f552",
    }
    display = (
        st.warning if view["title"] == "Under review" else getattr(st, view["color"])
    )
    display(icons[view["color"]] + " **" + view["title"] + "**\n\n" + view["message"])
    for action in view["actions"]:
        st.write("- " + action)
    st.markdown("**Next step**")
    st.caption(view["action"])
    if view["actions"] and view["human_review"]:
        st.caption(
            "Procurement is also reviewing this application. No action is needed for that review."
        )
    contact = os.getenv("PROCUREMENT_CONTACT_EMAIL", "")
    if contact and status != "APPROVED":
        st.caption("Procurement contact: " + contact)


def result(outcome, token):
    status_panel(outcome.status, outcome.issues)
    with st.expander("Save your tracking credentials", expanded=False):
        st.caption(
            "Keep both values private. You need them to track or correct this application."
        )
        st.code(outcome.application_id, language=None)
        st.caption("Application reference ? copy and save")
        st.code(token, language=None)
        st.caption("Private resume token ? never share publicly")
    try:
        saved_workflow(portal.retrieve(outcome.application_id, token))
    except ERRORS:
        st.caption(
            "Processing summary is temporarily unavailable. Your decision is saved."
        )
    if outcome.replayed:
        st.caption(
            "Your saved submission is shown. No duplicate application was created."
        )


def saved_workflow(package):
    from .email_delivery import delivery
    from .ui_workflow import persisted, render

    latest = package["latest"]
    mail = delivery(portal.db_path(), latest["run_id"])
    notice = any(n["run_id"] == latest["run_id"] for n in package["notifications"])
    with st.expander("Processing summary", expanded=False):
        render(
            persisted(
                latest["snapshot"].get("documents", []), latest["rules"], mail, notice
            )
        )
        st.caption(
            "States describe executed steps, not independent document authenticity or a guarantee of approval."
        )


def history_view(package):
    from .presentation import status_view, timestamp
    from .email_delivery import delivery

    latest = package["latest"]
    status_panel(latest["status"], latest["issues"])
    with st.expander("Application reference"):
        st.code(package["application_id"], language=None)
    saved_workflow(package)
    st.subheader("Notification history")
    if not package["notifications"]:
        st.caption("No notifications yet.")
    for notice in reversed(package["notifications"]):
        record = next(
            (r for r in package["history"] if r["run_id"] == notice["run_id"]), None
        )
        if not record:
            continue
        view = status_view(record["status"], record["issues"])
        title = ("Application updated - " if record["version"] > 1 else "") + view[
            "title"
        ]
        with st.expander(timestamp(notice["created_utc"]) + " - " + title):
            st.write("Your application update has been saved.")
            try:
                mail = delivery(portal.db_path(), record["run_id"])
                labels = {
                    "accepted": "Accepted by SMTP server; inbox delivery is not confirmed.",
                    "pending": "Pending delivery",
                    "sending": "Delivery in progress or unconfirmed",
                    "failed": "Email unavailable; this in-app update remains saved.",
                    "unknown": "Delivery unconfirmed",
                    "demo_address": "Disabled for sample email address",
                    "not_configured": "Email disabled or not configured",
                }
                st.caption("Email: " + labels.get(mail["status"], "Not requested"))
            except sqlite3.Error:
                st.caption("Email status unavailable")


def tracking():
    if st.session_state.get("authorized_application"):
        if st.button("Open another application"):
            st.session_state.pop("authorized_application", None)
            st.session_state.pop("correction", None)
            st.session_state.pop("active_draft", None)
            st.rerun()
    open_clicked = False
    if not st.session_state.get("authorized_application"):
        with st.form("resume"):
            reference = st.text_input(
                "Application reference", key="resume_reference", max_chars=128
            )
            token = st.text_input(
                "Private resume token",
                type="password",
                key="resume_secret",
                max_chars=256,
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
                # Re-render without the credential-entry form after authorization.
                st.rerun()
    authorized = st.session_state.get("authorized_application")
    if not authorized:
        return None
    try:
        package = portal.retrieve(*authorized)
    except ERRORS:
        st.error("Application is unavailable. Re-enter its reference and token.")
        return None
    history_view(package)
    plan = package["latest"]["actions"]
    if package["latest"]["status"] == "PENDING" and plan["retry_allowed"]:
        retry_key = "retry:" + package["latest"]["run_id"]
        if st.button("Retry Verification"):
            try:
                outcome = portal.retry_verification(
                    *authorized, submission_id=retry_key, emit=st.write
                )
                st.session_state["last_vendor_result"] = (outcome, authorized[1])
                st.rerun()
            except ERRORS:
                st.error(
                    "Retry could not commit. Existing information is retained; try again safely."
                )
    if package["latest"]["status"] == "PENDING" and (
        plan["documents"] or plan["fields"]
    ):
        if st.button("Prepare a corrected submission", type="primary"):
            st.session_state.pop("active_draft", None)
            st.session_state["correction"] = authorized
            for key in (*CONTACT, "clarification"):
                st.session_state["contact_" + key] = (
                    package["latest"]["snapshot"]["form"].get(key) or ""
                )
            st.session_state["upload_generation"] = uuid4().hex
        if st.session_state.get("correction") == authorized:
            return authorized

    return None


def intake(target=None):
    st.subheader("Contact details")
    st.caption("Who should we contact about this registration?")
    if target:
        st.info(
            "Only replace documents that need correction. Unchanged PDFs will be retained."
        )
    contact = {}
    plan = portal.retrieve(*target)["latest"]["actions"] if target else None
    old = portal.retrieve(*target)["latest"]["snapshot"]["form"] if target else {}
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
                horizontal=True,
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
        if target and old.get(key) and key not in plan["fields"]:
            contact[key] = old[key]
            continue
        st.session_state.setdefault(
            "contact_" + key,
            st.session_state.get("active_draft", {}).get("form", {}).get(key) or "",
        )
        contact[key] = cols[i % 2].text_input(
            LABELS[key],
            key="contact_" + key,
            max_chars=500,
            disabled=frozen
            or bool(target and old.get(key) and key not in plan["fields"]),
        )
    if target and "clarification" in plan["fields"]:
        contact["clarification"] = st.text_input(
            "Requested clarification", key="contact_clarification", max_chars=2000
        )
    _, issues = validate(contact)
    for key in ("email", "phone_number"):
        if contact[key] and key in issues:
            st.error(LABELS[key] + ": " + issues[key])
    generation = st.session_state.setdefault("upload_generation", uuid4().hex)
    files = [None] * 3
    if sample is not None:
        try:
            files = samples.documents(sample)
        except (ValueError, OSError):
            st.error("Sample PDFs are unavailable. Use your own synthetic uploads.")
    else:
        visible = [
            (i, k, t)
            for i, (k, t) in enumerate(
                zip(TYPES, ("GST certificate", "Company PAN", "Bank verification"))
            )
            if not target or k in plan["documents"]
        ]
        if visible:
            st.subheader("Business documents")
            st.caption(
                "Upload readable PDFs. Replace only the documents requested for a correction."
            )
        descriptions = {
            "gst_certificate": "Tax registration and registered business details",
            "pan_document": "Corporate identity and legal name",
            "bank_verification": "Account holder and banking details",
        }
        for col, (i, kind, title) in zip(st.columns(max(1, len(visible))), visible):
            card = col.container(border=True)
            with card:
                st.markdown("**" + title + "**")
                st.caption(descriptions[kind])
                upload = card.file_uploader(
                    title + (" — requested replacement" if target else ""),
                    type=["pdf"],
                    key="upload_" + kind + "_" + generation,
                    disabled=frozen,
                    label_visibility="collapsed",
                )
                files[i] = upload.getvalue() if upload else None
        if target and not visible:
            st.caption(
                "No document upload is requested. Correct only the indicated details."
            )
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
            from .ui_workflow import (
                initial,
                set_stage,
                event_update,
                render,
                document_stages,
            )

            trace = initial()
            set_stage(trace, 0, "active", "Receiving your documents")
            set_stage(trace, 1, "active", "Reading your documents")
            with st.status("Reading your documents", expanded=True) as status:
                detail = st.empty()
                with detail.container():
                    render(trace)

                def extraction_event(event):
                    event_update(trace, event)
                    with detail.container():
                        render(trace)

                try:
                    draft = portal.prepare(
                        contact,
                        files,
                        application_id=target[0] if target else None,
                        resume_token=target[1] if target else None,
                        emit=extraction_event,
                    )
                except ERRORS:
                    status.update(label="Extraction could not complete", state="error")
                    st.error(
                        "No verification was committed. Check file limits, contact details and database access, then retry."
                    )
                else:
                    st.session_state["active_draft"] = draft
                    with detail.container():
                        render(document_stages(draft["documents"]))
                    status.update(
                        label="Extraction completed — review required", state="complete"
                    )
    return contact


def review_view(contact, body=None):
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
    identity = [
        k for k in Form.model_fields if k not in CONTACT and k != "clarification"
    ]
    with st.expander("Review or correct extracted fields", expanded=True):
        cols = st.columns(2)
        for i, key in enumerate(identity):
            widget = "review_" + draft["preview_token"] + "_" + key
            initial = values.get(key) or ""
            read_only = frozen or (
                draft["application_id"] is not None
                and key not in (draft.get("allowed_fields") or [])
            )
            if key == "entity_type":
                options = ["", *COMPANY_TYPES]
                values[key] = cols[i % 2].selectbox(
                    "Company type",
                    options,
                    index=options.index(initial) if initial in options else 0,
                    key=widget,
                    disabled=read_only,
                    format_func=lambda x: x or "Unable to determine — needs correction",
                )
            else:
                values[key] = cols[i % 2].text_input(
                    key.replace("_", " ").capitalize(),
                    value=initial,
                    key=widget,
                    max_chars=500,
                    disabled=read_only,
                    type="password" if key == "account_number" else "default",
                )
    origins, corrections = provenance(values, draft["documents"])
    with st.expander("Where these details came from", expanded=False):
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
            from .ui_workflow import document_stages, event_update, render, set_stage

            trace = document_stages(draft["documents"])
            progress = st.progress(0.0)
            with st.status("Checking your application", expanded=True) as status:
                detail = st.empty()
                with detail.container():
                    render(trace)

                def update(line):
                    event_update(trace, line)
                    with detail.container():
                        render(trace)
                    finished = sum(
                        r["state"] in {"completed", "skipped", "failed"} for r in trace
                    )
                    # Never reach 100% until run() returns after its committed decision.
                    progress.progress(min(0.95, finished / len(trace)))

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
                    active = next(
                        (i for i, row in enumerate(trace) if row["state"] == "active"),
                        5,
                    )
                    set_stage(trace, active, "failed", "Processing could not complete")
                    with detail.container():
                        render(trace)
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
                    st.session_state["active_draft"] = draft
                    st.session_state["last_vendor_result"] = (
                        outcome,
                        draft["resume_token"],
                    )
                    if draft["application_id"]:
                        st.session_state.pop("correction", None)
                        st.session_state.pop("active_draft", None)
                    if body is not None:
                        body.empty()
                    st.rerun()
    if draft.get("outcome"):
        result(draft["outcome"], draft["resume_token"])


def vendor():
    journey = st.radio(
        "Choose your journey",
        ["New application", "Track or correct existing application"],
        key="journey",
        horizontal=True,
    )
    previous = st.session_state.get("previous_journey")
    if previous is not None and previous != journey:
        st.session_state.pop("active_draft", None)
        st.session_state.pop("correction", None)
    st.session_state["previous_journey"] = journey
    if journey == "New application":
        if not st.session_state.get("active_draft"):
            from .design import guide

            guide()
        if st.session_state.get("active_draft") and st.button(
            "Start another application"
        ):
            st.session_state.pop("active_draft", None)
            st.session_state["upload_generation"] = uuid4().hex
        completed = st.session_state.get("active_draft", {}).get("outcome")
        if completed:
            result(completed, st.session_state["active_draft"]["resume_token"])

            def track_own():
                st.session_state["authorized_application"] = (
                    completed.application_id,
                    st.session_state["active_draft"]["resume_token"],
                )
                st.session_state["journey"] = "Track or correct existing application"

            st.button("Track this application", on_click=track_own, type="primary")
        else:
            body = st.empty()
            with body.container():
                with st.expander(
                    "Your documents and contact details",
                    expanded=not bool(st.session_state.get("active_draft")),
                ):
                    contact = intake()
                review_view(contact, body)
    else:
        target = tracking()
        if target:
            body = st.empty()
            with body.container():
                with st.container(border=True):
                    contact = intake(target)
                review_view(contact, body)


def review_queue(data, code):
    from . import reviewer

    st.subheader("Procurement review queue")
    queue = data["review_queue"]
    if not queue:
        st.info("No unresolved human-review cases.")
    else:
        selected = st.selectbox(
            "Review application", [a["application_id"] for a in queue]
        )
        current = reviewer.inspect(selected, code)
        st.write(
            {
                "Application": selected,
                "Version": current["version"],
                "Status": current["status"],
            }
        )
        with st.expander("Current source evidence and master conflicts"):
            st.json(masked(current["snapshot"]))
            st.dataframe(masked(current["master_conflicts"]), hide_index=True)
            st.dataframe(masked(current["registry_relationships"]), hide_index=True)
            st.dataframe(
                masked([r.model_dump() for r in current["rules"]]), hide_index=True
            )
            st.write(current["communications"])
        issues = [
            i
            for i in current["issues"]
            if i.resolution_status == "OPEN" and i.human_review_required
        ]
        if not issues:
            st.info("This review changed in another session. Reload the dashboard.")
            return
        chosen = st.selectbox(
            "Review concern",
            range(len(issues)),
            format_func=lambda n: issues[n].vendor_message,
        )
        with st.form("procurement_action"):
            actor = st.text_input("Reviewer identity")
            action = st.selectbox(
                "Review action",
                ["retain_pending", "request_correction", "resolve", "reject"],
            )
            reason = st.text_area("Reason and justification")
            evidence = st.text_area("Supporting evidence / investigation reference")
            target = st.selectbox(
                "Requested document or field", ["", *TYPES, *CONTACT, "clarification"]
            )
            instructions = st.text_area(
                "Specific vendor-facing correction instructions"
            )
            policy = st.selectbox(
                "Blocking policy (rejection only)", ["", *reviewer.POLICIES]
            )
            commit = st.form_submit_button("Record reviewer action")
        if commit:
            try:
                outcome = reviewer.execute(
                    selected,
                    code,
                    actor=actor,
                    action=action,
                    issue_id=issues[chosen].issue_id,
                    reason=reason,
                    evidence=evidence,
                    based_on_run=current["run_id"],
                    document=target if target in TYPES else "",
                    field=target if target and target not in TYPES else "",
                    instructions=instructions,
                    policy_code=policy,
                )
                st.session_state["review_feedback"] = (
                    "Review committed: " + outcome.status
                )
                st.rerun()
            except ERRORS as exc:
                st.error(
                    str(exc)
                    if isinstance(exc, (ValueError, PermissionError))
                    else "Review could not commit. Reload and retry safely."
                )
    if st.session_state.get("review_feedback"):
        st.success(st.session_state["review_feedback"])
    with st.expander("Reviewer action audit"):
        st.json(masked(data["review_history"]))
    st.subheader("Processing-service queue")
    for item in data["service_queue"]:
        app = item["application_id"]
        current = reviewer.inspect(app, code)
        st.write(app + " — processing temporarily incomplete")
        diagnostic = next(
            i
            for i in current["issues"]
            if i.resolution_status == "OPEN"
            and i.resolution_owner in {"SYSTEM", "SYSTEM_ADMINISTRATOR"}
        )
        st.caption(diagnostic.internal_message or diagnostic.vendor_message)
        if st.button(
            "Retry after service/configuration recovery", key="admin_retry_" + app
        ):
            try:
                reviewer.execute(
                    app,
                    code,
                    actor="Configured demo administrator",
                    action="system_retry",
                    issue_id=diagnostic.issue_id,
                    reason="Service/configuration recovery retry requested",
                    based_on_run=current["run_id"],
                )
                st.rerun()
            except ERRORS:
                st.error(
                    "Processing retry could not commit. Retained evidence remains available."
                )


def email_workspace(code):
    from .email_delivery import audit, retry

    with st.expander("Email delivery audit and retries"):
        mail_rows, mail_attempts = audit(portal.db_path(), code)
        if mail_rows:
            st.dataframe(
                [
                    dict(
                        zip(
                            ("Run", "State", "Attempts", "Error category", "Updated"),
                            row,
                        )
                    )
                    for row in mail_rows
                ],
                hide_index=True,
            )
            st.write(
                "SMTP acceptance does not confirm inbox delivery. Maximum three attempts; uncertain sends are not resent."
            )
            eligible = [
                r[0]
                for r in mail_rows
                if r[1] in {"failed", "not_configured"} and r[2] < 3
            ]
            if eligible:
                selected_mail = st.selectbox("Email notification to retry", eligible)
                if st.button("Retry email delivery"):
                    try:
                        retry(portal.db_path(), selected_mail, code)
                        st.rerun()
                    except ERRORS:
                        st.error(
                            "Email retry unavailable. The application decision is unchanged."
                        )
            st.write(mail_attempts)
        else:
            st.caption("No email events yet.")


def application_workspace(data, code):
    st.subheader("Applications")
    st.caption(
        "Search current registrations, then open their evidence and decision history."
    )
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
        from .design import empty_state

        empty_state("applications" if not data["applications"] else "matches")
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


def operations_workspace(data):
    st.subheader("Operational performance")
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
    with st.expander("Sanitized technical failures"):
        st.write(data["technical_failures"] or "No recorded technical failures.")


def internal():
    from .design import empty_state

    with st.expander(
        "Workspace access",
        expanded=not procurement(st.session_state.get("procurement_code", "")),
    ):
        code = st.text_input(
            "Internal access code",
            type="password",
            key="procurement_code",
            max_chars=256,
        )
        st.caption("Procurement access is separate from vendor tracking credentials.")
    if not procurement(code):
        st.info(
            "Authorized procurement access is required to view applications and evidence."
        )
        return
    try:
        data = dashboard(code)
    except ERRORS:
        st.error("Could not read dashboard data.")
        return
    st.subheader("Workspace overview")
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
    applications, reviews, operations, notifications = st.tabs(
        ["Applications", "Review queue", "Operations", "Notifications"]
    )
    with applications:
        with st.expander("Recent application activity", expanded=False):
            from .presentation import timestamp

            recent = [
                {
                    "Business": r["snapshot"].get("form", {}).get("legal_name", ""),
                    "Status": r["status"].title(),
                    "Version": r["version"],
                    "Updated": timestamp(r["completed_utc"]),
                }
                for r in data["history"][:5]
            ]
            if recent:
                st.dataframe(recent, hide_index=True, width="stretch")
            else:
                st.caption("No verification activity yet.")
        application_workspace(data, code)
    with reviews:
        correction_queue = [
            a
            for a in data["applications"]
            if any(
                c in a["resolution_categories"]
                for c in ("AWAITING_VENDOR_DOCUMENTS", "AWAITING_VENDOR_DETAILS")
            )
        ]
        if not data["review_queue"]:
            empty_state("review")
        review_queue(data, code)
        with st.expander(
            "Awaiting vendor corrections", expanded=bool(correction_queue)
        ):
            if correction_queue:
                st.dataframe(correction_queue, hide_index=True, width="stretch")
            else:
                st.caption("No vendor corrections outstanding.")
    with operations:
        operations_workspace(data)
    with notifications:
        st.subheader("Notification delivery")
        email_workspace(code)
