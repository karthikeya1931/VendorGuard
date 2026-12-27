import sqlite3
import hashlib
import json
from pathlib import Path
from uuid import uuid4
import os
import streamlit as st
from pydantic import ValidationError
from vendorguard.workflow import run
from vendorguard.schemas import Form
from vendorguard.parser import TYPES
from vendorguard.config import load_local
from vendorguard.semantic import Settings
from vendorguard.database import initialize, connect, prior
from contextlib import closing

st.set_page_config(page_title="VendorGuard", layout="wide")
st.title("VendorGuard")
ready = load_local()
settings = Settings()
if ready and settings.enabled and settings.provider == "groq" and settings.model:
    st.caption(
        "Groq fallback enabled · Unresolved document excerpts may be sent to Groq."
    )
else:
    st.caption("Offline verification · No external API calls")
st.warning(
    "Synthetic data only. Approval is not identity verification or payment authorization."
)
keys = list(Form.model_fields)
if st.checkbox("Correct an existing application"):
    correction_id = st.text_input("Application ID", key="correction_id")
    if st.button("Load latest submission"):
        try:
            path = Path(os.getenv("DB_PATH", "data/vendor.db"))
            initialize(path)
            with closing(connect(path)) as db:
                row = db.execute(
                    "SELECT latest_version FROM applications WHERE application_id=?",
                    (correction_id,),
                ).fetchone()
            if not row:
                raise ValueError("Application not found")
            old, _ = prior(path, correction_id, row[0])
            st.session_state["correction_target"] = (correction_id, row[0])
            for key, value in old.items():
                st.session_state[key] = value or ""
        except (ValueError, sqlite3.Error, OSError):
            st.error("Could not load application. Check the ID and database.")
    if st.session_state.get("correction_target"):
        st.caption(
            "Unchanged PDFs are retained. Upload only replacements; all current rules will run again."
        )
else:
    st.session_state.pop("correction_target", None)
with st.form("vendor"):
    values = {}
    for heading, group in [
        ("Company", keys[:6]),
        ("Tax", keys[6:8]),
        ("Banking", keys[8:14]),
        ("Contact", keys[14:]),
    ]:
        st.subheader(heading)
        columns = st.columns(2)
        for i, key in enumerate(group):
            label = (
                key.upper()
                if key in ("pan", "ifsc", "gstin")
                else key.replace("_", " ").capitalize()
            )
            if key in ("trade_name", "phone_number"):
                label += " (optional)"
            if key == "date_of_incorporation":
                label += " (YYYY-MM-DD)"
            values[key] = columns[i % 2].text_input(
                label,
                key=key,
                max_chars=500,
                type="password" if key == "account_number" else "default",
            )
    st.subheader("Evidence")
    st.caption("Text-readable PDFs · default limit 5 MiB and 5 pages each")
    uploads = [
        col.file_uploader(label, type=["pdf"], key=kind)
        for col, label, kind in zip(
            st.columns(3),
            ["GST certificate", "Company PAN", "Bank verification"],
            TYPES,
        )
    ]
    submitted = st.form_submit_button("Verify vendor", type="primary")

if submitted:
    st.subheader("Verification log")
    progress = st.progress(0)
    events = []

    def update(line: str) -> None:
        events.append(line)
        st.text(line)
        progress.progress(min(len(events) / 9, 1.0))

    try:
        target = st.session_state.get("correction_target")
        pdfs = [u.getvalue() if u else None for u in uploads]
        binding = json.dumps(
            [
                values,
                target,
                [hashlib.sha256(p).hexdigest() if p else None for p in pdfs],
            ],
            sort_keys=True,
        )
        if st.session_state.get("submission_binding") != binding:
            st.session_state["submission_binding"] = binding
            st.session_state["submission_token"] = uuid4().hex
        result = run(
            values,
            pdfs,
            update,
            submission_id=st.session_state["submission_token"],
            application_id=target[0] if target else None,
            parent_version=target[1] if target else None,
        )
        progress.progress(1.0)
    except (sqlite3.Error, OSError, ValidationError, ValueError):
        st.error(
            "Verification could not complete. Check input lengths and database access, then retry."
        )
    else:
        display = (
            st.success
            if result.status == "APPROVED"
            else st.error
            if result.status == "REJECTED"
            else st.warning
        )
        display(result.status + " · " + result.message)
        st.caption(
            f"Application {result.application_id} · version {result.version} · run {result.run_id}"
        )
        if result.replayed:
            st.info(
                "This submission was already processed. Showing its committed result."
            )
        if result.review_type:
            st.caption(result.review_type)
        st.dataframe(
            [
                r.model_dump()
                for r in sorted(result.rules, key=lambda r: r.result == "PASS")
            ],
            hide_index=True,
            width="stretch",
        )
