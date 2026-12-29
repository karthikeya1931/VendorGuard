"""Cloud-only cost/abuse guard. No changes to extraction, policy or DB schema.

Limits are per process/session and reset on restart; live AI/email are therefore
hard-disabled rather than pretending this is a durable paid-service ledger.
"""

from collections import deque
import os
from threading import Lock
from time import monotonic
import streamlit as st


class Meter:
    def __init__(self):
        self.events = deque()
        self.lock = Lock()

    def allow(self, limit, seconds, clock=monotonic):
        with self.lock:
            now = clock()
            while self.events and self.events[0] <= now - seconds:
                self.events.popleft()
            if len(self.events) >= limit:
                return False
            self.events.append(now)
            return True


@st.cache_resource
def shared_meter(kind):
    return Meter()


def safe_environment():
    # These are enforced even if a deployment accidentally supplies enabled flags.
    os.environ["LLM_ENABLED"] = "false"
    os.environ["LLM_MAX_CALLS"] = "0"
    os.environ["EMAIL_ENABLED"] = "false"
    os.environ.setdefault("DB_PATH", "data/community-demo.db")
    os.environ["MAX_PDF_BYTES"] = str(
        min(5242880, max(1, int(os.getenv("MAX_PDF_BYTES", "5242880"))))
    )
    os.environ["MAX_PDF_PAGES"] = str(
        min(5, max(1, int(os.getenv("MAX_PDF_PAGES", "5"))))
    )


def bad_code(code):
    return not 24 <= len(code) <= 256 or code.upper().startswith(
        ("REPLACE_", "CHANGE_", "YOUR_")
    )


def guard():
    # Accessing secrets initializes root-level secrets as environment variables.
    # Missing secrets is handled as a closed gate, never by loading a real .env.
    try:
        list(st.secrets.keys())
    except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
        pass
    safe_environment()
    st.set_page_config(page_title="VendorGuard", page_icon="\U0001f6e1", layout="wide")
    procurement = os.getenv("PROCUREMENT_ACCESS_CODE", "")
    if procurement and bad_code(procurement):
        st.error(
            "Demo access is not configured. The operator must set distinct private review and procurement codes."
        )
        st.stop()
    session_meter = st.session_state.setdefault("public_demo_rerun_meter", Meter())
    if not session_meter.allow(60, 600) or not shared_meter("reruns").allow(180, 600):
        st.warning(
            "The demonstration activity limit has been reached. Please try again later."
        )
        st.stop()
    st.caption(
        "Public demo: fictional data and temporary storage only. Live AI and email are disabled."
    )
