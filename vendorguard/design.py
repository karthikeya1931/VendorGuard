"""Local, static presentation assets. Never interpolates vendor/PDF content."""

from pathlib import Path
import streamlit as st


def apply_theme():
    st.html(
        "<style>"
        + Path(__file__).with_name("styles.css").read_text(encoding="utf-8")
        + "</style>"
    )


def brand():
    st.html(
        '<div class="vg-brand"><div class="vg-mark" aria-hidden="true">VG</div>'
        "<div><strong>VendorGuard</strong><small>ONBOARDING WORKSPACE</small></div></div>"
    )


def hero(internal=False):
    if internal:
        st.html(
            '<section class="vg-hero"><div class="vg-eyebrow">Procurement workspace</div>'
            "<h1>Every application.<br>A clearer next step.</h1>"
            "<p>Review exceptions, follow the evidence and keep vendor onboarding moving.</p>"
            '<div class="vg-hero-line"></div></section>'
        )
    else:
        st.html(
            '<section class="vg-hero"><div class="vg-eyebrow">Vendor portal / Document-first onboarding</div>'
            "<h1>A clear path from<br>documents to decision.</h1>"
            "<p>Share your business documents, review the details and track your registration in one place.</p>"
            '<div class="vg-hero-line"></div></section>'
        )


def guide():
    st.html(
        '<div class="vg-guide" aria-label="Application guide, not execution status">'
        "<div><span>01</span><strong>Share your documents</strong><small>GST, PAN and bank verification</small></div>"
        "<div><span>02</span><strong>Review the details</strong><small>Confirm what your documents tell us</small></div>"
        "<div><span>03</span><strong>Follow your application</strong><small>A decision and a clear next action</small></div></div>"
    )


def empty_state(kind):
    # Fixed copy only: no database or vendor strings enter HTML.
    content = {
        "applications": (
            "Your workspace starts here",
            "Applications will appear here after a vendor submits and confirms their documents.",
        ),
        "review": (
            "Nothing waiting for human review",
            "Cases requiring procurement attention will appear in this queue.",
        ),
        "matches": (
            "No matching applications",
            "Try a different name, reference or status filter.",
        ),
    }
    title, body = content[kind]
    st.html(f'<div class="vg-empty"><strong>{title}</strong><p>{body}</p></div>')
