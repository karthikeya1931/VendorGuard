"""VendorGuard document-first portal and separately gated procurement view."""

import streamlit as st
from vendorguard.config import load_local


def main():
    load_local()
    from vendorguard.ui import vendor, internal

    st.set_page_config(page_title="VendorGuard", layout="wide")
    st.title("VendorGuard")
    st.caption("Vendor onboarding · Synthetic-data demonstration")
    st.warning(
        "Use fictional data only. Offline checks do not verify real identity, document authenticity or bank ownership."
    )
    workspace = st.sidebar.radio(
        "Workspace", ["Vendor portal", "Procurement dashboard"]
    )
    if workspace == "Vendor portal":
        vendor()
    else:
        internal()


main()
