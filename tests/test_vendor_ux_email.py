from contextlib import closing
import json
import pytest
from streamlit.testing.v1 import AppTest
from vendorguard import email_delivery as mail, portal
from vendorguard.database import connect
from vendorguard.presentation import clean, status_view, timestamp

from tests.test_m4 import draft
from tests.test_m3 import rows

pytest_plugins = ["tests.test_email_delivery"]


def issue(owner, message="Please provide the corrected document."):
    from vendorguard.schemas import Issue

    return Issue(
        issue_id="test",
        rule_code="INTERNAL_CODE",
        action_type="REQUEST_CLARIFICATION",
        resolution_owner=owner,
        vendor_message=message,
        internal_message="PRIVATE DIAGNOSTIC",
        human_review_required=owner == "PROCUREMENT_REVIEWER",
    )


@pytest.mark.parametrize(
    "status,owner,title",
    [
        ("APPROVED", None, "Approved"),
        ("REJECTED", None, "Not approved"),
        ("PENDING", "VENDOR", "Action required"),
        ("PENDING", "PROCUREMENT_REVIEWER", "Under review"),
        ("PENDING", "SYSTEM_ADMINISTRATOR", "Processing delayed"),
    ],
)
def test_safe_statuses(status, owner, title):
    view = status_view(status, [issue(owner)] if owner else [])
    assert view["title"] == title
    assert "PRIVATE DIAGNOSTIC" not in json.dumps(view)
    assert "INTERNAL_CODE" not in json.dumps(view)
    if owner != "VENDOR":
        assert view["actions"] == []


def test_harmless_formatting():
    assert clean(r"First\nSecond") == "First\nSecond"
    assert timestamp("2026-12-28T10:30:00+00:00") == "28 Dec 2026, 10:30 UTC"
    assert timestamp("bad") == "Time unavailable"


def test_mixed_issues_only_vendor_actions():
    view = status_view(
        "PENDING",
        [issue("VENDOR"), issue("PROCUREMENT_REVIEWER", "Internal review detail")],
    )
    assert len(view["actions"]) == 1 and view["human_review"]
    assert "Internal review detail" not in json.dumps(view)


def test_retry_is_authorized_bounded_and_audited(db, smtp, monkeypatch):
    monkeypatch.setenv("PROCUREMENT_ACCESS_CODE", "test-access")
    monkeypatch.setattr(
        mail, "smtp_send", lambda *args: ("failed", "SMTPAuthenticationError")
    )
    review = draft()
    result = portal.submit(
        review, review["form"] | {"email": "vendor@inbox.local"}, True
    )
    with pytest.raises(PermissionError):
        mail.retry(db, result.run_id, "wrong")
    for _ in range(5):
        mail.retry(db, result.run_id, "test-access")
    assert mail.delivery(db, result.run_id)["attempts"] == 3
    assert rows(db, "SELECT count(*) FROM email_attempts") == [(3,)]
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(1,)]
    with pytest.raises(PermissionError):
        mail.audit(db, "wrong")


def test_unknown_send_never_retried(db, smtp, monkeypatch):
    monkeypatch.setenv("PROCUREMENT_ACCESS_CODE", "test-access")
    monkeypatch.setattr(
        mail,
        "smtp_send",
        lambda *args: (_ for _ in ()).throw(RuntimeError("secret-value")),
    )
    review = draft()
    result = portal.submit(
        review, review["form"] | {"email": "vendor@inbox.local"}, True
    )
    assert result.status == "APPROVED"
    mail.retry(db, result.run_id, "test-access")
    assert mail.delivery(db, result.run_id)["attempts"] == 1
    assert "secret-value" not in str(rows(db, "SELECT * FROM email_attempts"))


def test_html_escaping_urls_and_no_secrets(db, smtp, monkeypatch):
    monkeypatch.setenv(
        "PUBLIC_APP_URL", "https://example.org/track?token=secret#private"
    )
    review = draft()
    result = portal.submit(
        review,
        review["form"] | {"email": "vendor@inbox.local", "contact_person": "<Contact>"},
        True,
    )
    msg = smtp[0]
    plain = msg.get_body(preferencelist=("plain",)).get_content()
    html = msg.get_body(preferencelist=("html",)).get_content()
    assert "&lt;Contact&gt;" in html and "<Contact>" not in html
    assert "https://example.org/track" in plain and "token=secret" not in plain
    assert review["resume_token"] not in msg.as_string()
    assert "unit-password" not in msg.as_string()
    assert mail.delivery(db, result.run_id)["status"] == "accepted"


@pytest.mark.parametrize(
    "status,owner,title",
    [
        ("APPROVED", None, "Approved"),
        ("REJECTED", None, "Not approved"),
        ("PENDING", "VENDOR", "Action required"),
        ("PENDING", "PROCUREMENT_REVIEWER", "Under review"),
        ("PENDING", "SYSTEM_ADMINISTRATOR", "Processing delayed"),
    ],
)
def test_email_categories(db, smtp, status, owner, title):
    review = draft()
    outcome = portal.submit(review, review["form"], True)
    with closing(connect(db)) as con, con:
        con.execute("DELETE FROM email_outbox WHERE run_id=?", (outcome.run_id,))
        mail.enqueue(
            con,
            outcome.run_id,
            "vendor@inbox.local",
            outcome.application_id,
            2,
            status,
            "DO NOT EXPOSE INTERNAL CODE",
            issues=[issue(owner)] if owner else [],
            contact_name="Contact",
            corrected=True,
        )
    mail.dispatch(db, outcome.run_id)
    text = smtp[0].get_body(preferencelist=("plain",)).get_content()
    assert title in text and "Corrected application received" in text
    assert "DO NOT EXPOSE" not in text and "INTERNAL_CODE" not in text


def test_vendor_tracking_hides_audit_and_credentials(db, monkeypatch):
    review = draft("C1")
    outcome = portal.submit(review, review["form"], True)
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["journey"] = "Track or correct existing application"
    app.session_state["authorized_application"] = (
        outcome.application_id,
        review["resume_token"],
    )
    app.run()
    assert not app.exception
    assert not any(
        t.key in {"resume_reference", "resume_secret"} for t in app.text_input
    )
    headings = str([h.value for h in app.subheader])
    assert "Version history" not in headings
    assert not app.json
    assert "Detailed unresolved controls" not in str([e.label for e in app.expander])
    assert any(b.label == "Prepare a corrected submission" for b in app.button)
