"""Presentation regressions. Real workflow coverage remains in existing tests."""

from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from vendorguard.ui_workflow import (
    initial,
    document_stages,
    event_update,
    persisted,
    workflow_html,
    set_stage,
)
from vendorguard.email_templates import render_email


def test_no_work_is_invented_before_processing():
    assert all(r["state"] == "pending" for r in initial())
    assert document_stages([]) == initial()
    rows = initial()
    event_update(rows, "unknown event containing Cross-document checks complete")
    assert rows == initial()
    from hashlib import sha256

    assert (
        document_stages([{"digest": sha256(b"").hexdigest()}])[0]["state"] == "failed"
    )
    assert (
        document_stages(
            [{"digest": "uploaded-document-hash", "fields": {"pan": "TEST"}}]
        )[0]["state"]
        == "completed"
    )


def test_actual_stage_events_and_commit_boundary():
    rows = initial()
    event_update(rows, "12.3 ms | Structural checks complete")
    assert rows[3]["state"] == "active"
    event_update(rows, "13 ms | Cross-document checks complete")
    assert rows[3]["state"] == "completed" and rows[4]["state"] == "active"
    event_update(
        rows, "14 ms | Current vendor master and fictional policy screening complete"
    )
    assert rows[4]["state"] == "completed" and rows[5]["state"] == "active"
    event_update(rows, "15 ms | Decision evaluated; committing audit and notification")
    assert rows[5]["state"] == "active" and rows[6]["state"] == "pending"
    event_update(rows, "16 ms | Committed")
    assert rows[5]["state"] == "completed" and rows[6]["state"] == "active"
    event_update(
        rows, "17 ms | Previously committed submission returned without new processing"
    )
    assert "reused" in rows[5]["detail"]


def test_ai_is_reported_only_with_actual_attempts():
    rows = document_stages(
        [
            {
                "fields": {"document_type": "BANK"},
                "method": "llm-assisted",
                "cache_hit": True,
                "llm_calls": 0,
            }
        ]
    )
    assert rows[2]["state"] == "skipped"
    rows = document_stages([{"fields": {}, "llm_calls": 1, "error": "provider error"}])
    assert rows[1]["state"] == "failed" and rows[2]["state"] == "failed"
    rows = document_stages([{"fields": {"account_type": "Current"}, "llm_calls": 1}])
    assert rows[2]["state"] == "completed"
    rows = initial()
    event_update(
        rows, "bank_verification: llm-assisted; cache miss; API attempts 1; extracted"
    )
    assert rows[2]["state"] == "completed"
    event_update(rows, "bank_verification: deterministic; API attempts 0; extracted")
    assert rows[2]["state"] == "completed"


@pytest.mark.parametrize(
    "mail,state,part",
    [
        ("accepted", "completed", "inbox unconfirmed"),
        ("failed", "failed", "email unavailable"),
        ("unknown", "pending", "unconfirmed"),
        ("sending", "pending", "unconfirmed"),
        ("pending", "pending", "pending"),
        ("not_configured", "completed", "disabled"),
        ("demo_address", "completed", "skipped"),
        ("not_requested", "completed", "saved"),
    ],
)
def test_notification_display_does_not_claim_inbox_delivery(mail, state, part):
    rows = persisted([], [], {"status": mail}, True)
    assert rows[6]["state"] == state and part in rows[6]["detail"]
    assert persisted([], [], {"status": "accepted"}, False)[6]["state"] == "pending"


def test_persisted_rule_execution_not_inferred_as_approval():
    rows = persisted(
        [],
        [
            {"stage": "Compare", "result": "FAIL"},
            {"stage": "Screen", "result": "UNABLE_TO_VERIFY"},
        ],
    )
    assert rows[3]["state"] == "completed" and rows[4]["state"] == "failed"
    assert "approved" not in workflow_html(rows).lower()


def test_html_boundary_and_no_external_assets():
    rows = initial()
    set_stage(rows, 1, "active", '<script>alert("x")</script>')
    html = workflow_html(rows)
    assert "<script>" not in html and "&lt;script&gt;" in html
    with pytest.raises(ValueError):
        set_stage(rows, 1, "invented", "not allowed")
    rows[1]["label"] = "Untrusted label"
    with pytest.raises(ValueError):
        workflow_html(rows)
    css = Path("vendorguard/styles.css").read_text(encoding="utf-8")
    assert "@import" not in css and "url(" not in css
    html = render_email('<img src=x onerror="alert(1)">\nApproved')
    assert "<img" not in html and "&lt;img" in html and "<br>" in html
    assert "https://" not in html and "<script" not in html


def test_dashboard_tabs_only_after_authorization(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "dashboard.db"))
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setenv("EMAIL_ENABLED", "false")
    monkeypatch.setenv("PROCUREMENT_ACCESS_CODE", "ui-test-only")
    app = AppTest.from_file("app.py", default_timeout=20).run()
    next(r for r in app.radio if r.label == "Workspace").set_value(
        "Procurement dashboard"
    ).run()
    assert not app.metric and not app.tabs
    next(f for f in app.text_input if f.key == "procurement_code").set_value(
        "ui-test-only"
    ).run()
    assert not app.exception
    assert [t.label for t in app.tabs] == [
        "Applications",
        "Review queue",
        "Operations",
        "Notifications",
    ]
    assert app.metric[0].value == "0"


def test_successful_tracking_handoff_hides_credentials(tmp_path, monkeypatch):
    from tests.test_m4 import draft, button
    from vendorguard import portal

    monkeypatch.setenv("DB_PATH", str(tmp_path / "tracking.db"))
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setenv("EMAIL_ENABLED", "false")
    submission = draft("C1")
    outcome = portal.submit(submission, submission["form"], True)
    app = AppTest.from_file("app.py", default_timeout=20).run()
    next(r for r in app.radio if r.key == "journey").set_value(
        "Track or correct existing application"
    ).run()
    next(f for f in app.text_input if f.key == "resume_reference").set_value(
        outcome.application_id
    )
    next(f for f in app.text_input if f.key == "resume_secret").set_value(
        submission["resume_token"]
    )
    button(app, "Open application").click().run()
    assert not app.exception
    assert not any(
        f.key in {"resume_reference", "resume_secret"} for f in app.text_input
    )
    assert any(b.label == "Prepare a corrected submission" for b in app.button)
