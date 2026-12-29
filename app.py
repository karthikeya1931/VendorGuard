"""VendorGuard document-first portal and separately gated procurement view."""

import streamlit as st
from vendorguard.config import load_local


def main():
    load_local()
    from vendorguard.ui import vendor, internal

    st.set_page_config(page_title="VendorGuard", page_icon="\U0001f6e1", layout="wide")
    st.title("VendorGuard")
    st.caption("Vendor onboarding | Synthetic-data demonstration")
    st.caption("Demonstration only - Use fictional data.")
    with st.expander("About this demonstration"):
        st.write(
            "Document checks do not independently verify identity, authenticity or bank ownership. Synthetic data only."
        )
    st.sidebar.caption("Evidence-grounded onboarding | Synthetic demonstration")
    workspace = st.sidebar.radio(
        "Workspace", ["Vendor portal", "Procurement dashboard"]
    )
    st.sidebar.caption(
        "Vendors: submit or securely resume an application. Procurement: authorized review and history."
    )
    if workspace == "Vendor portal":
        vendor()
    else:
        internal()


main()
