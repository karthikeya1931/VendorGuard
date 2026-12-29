"""VendorGuard document-first portal and separately gated procurement view."""

import streamlit as st
from vendorguard.config import load_local


def main():
    load_local()
    from vendorguard.ui import vendor, internal

    st.set_page_config(page_title="VendorGuard", page_icon="\U0001f6e1", layout="wide")
    from vendorguard.design import apply_theme, brand, hero

    apply_theme()
    with st.sidebar:
        brand()
    st.sidebar.caption("YOUR WORKSPACE")
    workspace = st.sidebar.radio(
        "Workspace",
        ["Vendor portal", "Procurement dashboard"],
        key="workspace",
        label_visibility="collapsed",
    )
    st.sidebar.caption(
        "Vendor portal: submit and track. Procurement: authorized review and operations."
    )
    with st.sidebar.expander("About this demonstration"):
        st.write(
            "Synthetic data only. Document checks do not independently verify identity, authenticity or bank ownership."
        )
    st.sidebar.caption("DEMONSTRATION · FICTIONAL DATA ONLY")
    hero(internal=workspace != "Vendor portal")
    if workspace == "Vendor portal":
        vendor()
    else:
        internal()


main()
