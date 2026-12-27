import sqlite3
import streamlit as st
from pydantic import ValidationError
from vendorguard.workflow import run
from vendorguard.schemas import Form
from vendorguard.parser import TYPES
from vendorguard.config import load_local
from vendorguard.semantic import Settings

st.set_page_config(page_title="VendorGuard", layout="wide")
st.title("VendorGuard")
ready = load_local()
settings = Settings()
if ready and settings.enabled and settings.provider == "groq" and settings.model:
    st.caption("Groq fallback enabled · Unresolved document excerpts may be sent to Groq.")
else:
    st.caption("Offline verification · No external API calls")
st.warning(
    "Synthetic data only. Approval is not identity verification or payment authorization."
)
keys = list(Form.model_fields)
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
        result = run(values, [u.getvalue() if u else b"" for u in uploads], update)
    except (sqlite3.Error, OSError, ValidationError):
        st.error(
            "Verification could not complete. Check input lengths and database access, then retry."
        )
    else:
        display = st.success if result.status == "APPROVED" else st.warning
        display(result.status + " · " + result.message)
        st.caption("Application " + result.application_id)
        st.dataframe(
            [
                r.model_dump()
                for r in sorted(result.rules, key=lambda r: r.result == "PASS")
            ],
            hide_index=True,
            width="stretch",
        )
