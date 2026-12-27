"""Independent action-permission, audit, retry and review acceptance tests."""

import sqlite3
import pymupdf
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError

import pytest
from streamlit.testing.v1 import AppTest

from vendorguard import issues, portal, reviewer, router
from vendorguard.access import issue_existing
from vendorguard.database import connect, initialize, LEGACY
from vendorguard.parser import TYPES
from vendorguard.reporting import dashboard
from vendorguard.schemas import Document, RuleResult
from vendorguard.workflow import run
from tests.test_m3 import CASES, TODAY, files, rows, submit
from tests.test_m4 import contact, draft, button, upload_mock
from tests.test_m2 import controlled

CODE = "review-test-only"


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "resolution.db"
    monkeypatch.setenv("DB_PATH", str(path))
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setenv("SMTP_ENABLED", "false")
    monkeypatch.setenv("PROCUREMENT_ACCESS_CODE", CODE)
    return path


def state(db, app):
    with closing(connect(db)) as con:
        return issues.latest(con, app)


def act(current, **kwargs):
    issue = next(
        i
        for i in current["issues"]
        if i.human_review_required and i.resolution_status == "OPEN"
    )
    return reviewer.execute(
        current["snapshot"]["application_id"]
        if "application_id" in current["snapshot"]
        else kwargs.pop("app"),
        CODE,
        actor="Demo reviewer",
        issue_id=issue.issue_id,
        reason="Investigated synthetic evidence",
        based_on_run=current["run_id"],
        **kwargs,
    )


@pytest.mark.parametrize(
    "failure,owner,uploads,retry",
    [
        ("MISSING", "VENDOR", True, False),
        ("WRONG_TYPE", "VENDOR", True, False),
        ("INVALID_FILE", "VENDOR", True, False),
        ("SCANNED", "VENDOR", True, False),
        ("LIMIT", "VENDOR", True, False),
        ("MISSING_INFORMATION", "VENDOR", True, False),
        ("UNCERTAIN", "PROCUREMENT_REVIEWER", False, False),
        ("CONFLICT", "PROCUREMENT_REVIEWER", False, False),
        ("TRANSIENT", "SYSTEM", False, True),
        ("CONFIGURATION", "SYSTEM_ADMINISTRATOR", False, False),
    ],
)
def test_document_action_matrix(failure, owner, uploads, retry):
    rule = RuleResult(
        rule_id=TYPES[1],
        stage="Extraction",
        result="UNABLE_TO_VERIFY",
        severity="correctable",
        evidence="",
        explanation="not verified",
        required_action="",
    )
    docs = [{}, {"failure_type": failure}, {}]
    result = issues.derive("independent-app", [rule], {"documents": docs})
    assert len(result) == 1
    issue = result[0]
    assert (issue.resolution_owner, issue.reupload_allowed, issue.retry_allowed) == (
        owner,
        uploads,
        retry,
    )
    plan = issues.summary(result)
    assert plan["documents"] == ([TYPES[1]] if uploads else [])
    assert plan["retry_allowed"] == retry


def test_missing_and_wrong_document_real_extraction(db):
    data = files(CASES["A1"])
    missing = run(CASES["A1"]["form_input"], [data[0], None, data[2]], today=TODAY)
    assert missing.status == "PENDING"
    assert issues.summary(missing.issues)["documents"] == [TYPES[1]]
    wrong = run(CASES["A1"]["form_input"], [data[0], data[2], data[2]], today=TODAY)
    assert wrong.status == "PENDING"
    assert next(i for i in wrong.issues if i.rule_code == TYPES[1]).reupload_allowed
    fixed = run(
        None,
        [None, data[1], None],
        application_id=missing.application_id,
        parent_version=1,
        today=TODAY,
    )
    assert fixed.status == "APPROVED" and fixed.version == 2


def test_closed_and_human_only_backend_permissions(db):
    approved = submit()
    duplicate = submit()
    assert duplicate.status == "PENDING"
    assert issues.summary(duplicate.issues)["human_review"]
    assert not issues.summary(duplicate.issues)["documents"]
    for outcome in (approved, duplicate):
        token = issue_existing(db, outcome.application_id)
        with pytest.raises(ValueError):
            portal.prepare(
                contact(),
                files(CASES["A1"]),
                application_id=outcome.application_id,
                resume_token=token,
            )
        with pytest.raises(ValueError):
            portal.retry_verification(
                outcome.application_id, token, submission_id="invalid-" + outcome.run_id
            )
    assert rows(db, "SELECT count(*) FROM runs") == [(2,)]


def test_pan_only_and_unauthorized_replacement(db):
    preview = draft("C1")
    pending = portal.submit(preview, preview["form"], True)
    plan = issues.summary(pending.issues)
    assert plan["documents"] == [TYPES[1]]
    with pytest.raises(PermissionError):
        portal.retrieve(pending.application_id, "wrong-token")
    with pytest.raises(ValueError, match="not requested"):
        portal.prepare(
            contact("C1"),
            [files(CASES["A1"])[0], None, None],
            application_id=pending.application_id,
            resume_token=preview["resume_token"],
        )
    corrected = portal.prepare(
        contact("C1"),
        [None, files(CASES["C2"])[1], None],
        application_id=pending.application_id,
        resume_token=preview["resume_token"],
    )
    result = portal.submit(corrected, corrected["form"], True)
    assert result.status == "APPROVED" and result.version == 2
    assert any(
        i.resolution_status == "RESOLVED"
        for i in state(db, result.application_id)["issues"]
    )


def test_contact_only_correction(db):
    form = dict(CASES["A1"]["form_input"], email="invalid")
    pending = run(form, files(CASES["A1"]), today=TODAY)
    assert pending.status == "PENDING"
    plan = issues.summary(pending.issues)
    assert "email" in plan["fields"] and not plan["documents"]
    corrected = run(
        dict(form, email="buyer@synthetic.example"),
        [None] * 3,
        application_id=pending.application_id,
        parent_version=1,
        today=TODAY,
    )
    assert corrected.status == "APPROVED"


def test_real_transient_retry_same_version_and_idempotency(db):
    calls = []

    def client(payload, timeout):
        calls.append(1)
        if len(calls) <= 2:
            raise TimeoutError("synthetic timeout")
        return controlled(payload, timeout)

    pending = submit("B1", client=client)
    assert pending.status == "PENDING" and pending.technical_status == "incomplete"
    assert issues.summary(pending.issues)["retry_allowed"]
    token = issue_existing(db, pending.application_id)
    result = portal.retry_verification(
        pending.application_id, token, submission_id="bounded-retry", client=client
    )
    assert result.status == "APPROVED" and result.version == 1
    replay = portal.retry_verification(
        pending.application_id, token, submission_id="bounded-retry", client=client
    )
    assert replay.replayed and replay.run_id == result.run_id
    assert rows(db, "SELECT count(*) FROM application_versions") == [(1,)]
    assert rows(db, "SELECT count(*) FROM runs") == [(2,)]
    assert len(calls) == 3


def test_config_error_admin_recovery(db):
    def denied(payload, timeout):
        raise HTTPError("https://synthetic.example", 401, "Unauthorized", {}, None)

    pending = submit("B1", client=denied)
    current = state(db, pending.application_id)
    issue = next(
        i for i in current["issues"] if i.resolution_owner == "SYSTEM_ADMINISTRATOR"
    )
    assert not issue.retry_allowed and not issue.reupload_allowed
    with pytest.raises(ValueError):
        run(
            None,
            [None] * 3,
            application_id=pending.application_id,
            parent_version=1,
            retry=True,
            client=controlled,
            today=TODAY,
        )
    recovered = reviewer.execute(
        pending.application_id,
        CODE,
        actor="Administrator",
        action="system_retry",
        issue_id=issue.issue_id,
        reason="Configuration restored",
        based_on_run=pending.run_id,
        client=controlled,
    )
    assert recovered.status == "APPROVED" and recovered.version == 1
    assert (
        "access_code" not in rows(db, "SELECT details_json FROM review_actions")[0][0]
    )


def test_review_request_and_mandatory_bypass_prevention(db):
    pending = submit("C1")
    # Disable tax-source priority: the same contradiction now needs investigation.
    # Pure issue-policy tests below cover that alternative; this case uses a duplicate GST review.
    submit("A1")
    duplicate = submit("A1")
    current = state(db, duplicate.application_id)
    with pytest.raises(PermissionError):
        reviewer.inspect(duplicate.application_id, "wrong")
    with pytest.raises(ValueError, match="cannot be overridden"):
        act(
            current,
            app=duplicate.application_id,
            action="resolve",
            evidence="Investigation",
        )
    requested = act(
        current,
        app=duplicate.application_id,
        action="request_correction",
        document=TYPES[1],
        instructions="Provide a corrected PAN after procurement investigation.",
    )
    assert requested.status == "PENDING" and requested.version == 1
    assert issues.summary(requested.issues)["documents"] == [TYPES[1]]
    assert rows(db, "SELECT count(*) FROM review_actions") == [(1,)]
    with pytest.raises(ValueError, match="changed"):
        act(current, app=duplicate.application_id, action="retain_pending")
    assert pending.status == "PENDING"


def test_shared_bank_resolve_revalidates_and_audits(db):
    submit("A1")
    pending = submit("D1")
    current = state(db, pending.application_id)
    resolved = act(
        current,
        app=pending.application_id,
        action="resolve",
        evidence="Synthetic joint treasury mandate verified",
    )
    assert resolved.status == "APPROVED" and resolved.version == 1
    assert (
        next(r for r in resolved.rules if r.rule_id == "SHARED_BANK_ACCOUNT").basis
        == "reviewer_resolution"
    )
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(2,)]
    assert rows(db, "SELECT count(*) FROM application_versions") == [(2,)]
    assert rows(db, "SELECT count(*) FROM review_actions") == [(1,)]
    with closing(connect(db)) as con, pytest.raises(sqlite3.IntegrityError):
        con.execute("DELETE FROM review_actions")


def test_reviewer_rejection_requires_configured_policy(db):
    submit("A1")
    pending = submit("D1")
    current = state(db, pending.application_id)
    with pytest.raises(ValueError, match="configured"):
        act(
            current,
            app=pending.application_id,
            action="reject",
            policy_code="ARBITRARY",
            evidence="notes",
        )
    rejected = act(
        current,
        app=pending.application_id,
        action="reject",
        policy_code="FICTIONAL_INTERNAL_EXCLUSION",
        evidence="Confirmed synthetic policy record",
    )
    assert (
        rejected.status == "REJECTED"
        and not issues.summary(rejected.issues, rejected.status)["documents"]
    )
    with pytest.raises(ValueError, match="closed"):
        run(
            None,
            [None] * 3,
            application_id=pending.application_id,
            parent_version=1,
            today=TODAY,
        )
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(1,)]


def test_concurrent_review_stale_action(db):
    submit("A1")
    pending = submit("D1")
    current = state(db, pending.application_id)

    def review(_):
        try:
            return act(current, app=pending.application_id, action="retain_pending")
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(review, range(2)))
    assert sum(o is not None for o in outcomes) == 1
    assert rows(db, "SELECT count(*) FROM review_actions") == [(1,)]


def test_original_schema_migration_preserves_fk_and_snapshots(db):
    old = LEGACY.replace(
        "message TEXT NOT NULL);",
        "message TEXT NOT NULL,UNIQUE(application_id,version));",
    )
    with closing(sqlite3.connect(db)) as con, con:
        con.executescript(old)
        con.execute(
            "INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                "old-run",
                "old-app",
                1,
                "2026-01-01",
                "2026-01-01",
                "old-policy",
                "completed",
                "PENDING",
                "{}",
                "[]",
                "original message",
            ),
        )
        con.execute(
            "INSERT INTO vendor_master VALUES(?,?,?,?,?,?,?)",
            (
                "old-master",
                "old-run",
                "Synthetic",
                "SYNTH1234X",
                "synthetic-gst",
                "123",
                "TEST0000001",
            ),
        )
    initialize(db)
    assert db.with_name("resolution.before-resolution-migration.db").exists()
    assert rows(db, "PRAGMA foreign_key_check") == []
    assert rows(db, "SELECT snapshot,message FROM runs") == [("{}", "original message")]
    assert rows(db, "SELECT count(*) FROM run_issues") == [(3,)]
    assert rows(db, "SELECT run_id FROM vendor_master") == [("old-run",)]
    initialize(db)
    assert rows(db, "SELECT count(*) FROM issue_events") == [(3,)]


def test_dashboard_retry_uses_latest_run(db):
    submit("A1")
    pending = submit("D1")
    current = state(db, pending.application_id)
    act(current, app=pending.application_id, action="retain_pending")
    report = dashboard(CODE)
    assert report["total"] == 2 and report["run_count"] == 3
    assert len(report["review_queue"]) == 1
    assert report["pending_corrections"] == 0 and report["high_risk"] == 1
    assert report["review_queue"][0]["run_id"] != pending.run_id


def test_ui_human_only_and_requested_pan_only(db, monkeypatch):
    submit("A1")
    pending = submit("D1")
    token = issue_existing(db, pending.application_id)
    uploaded = {}
    upload_mock(monkeypatch, uploaded)
    app = AppTest.from_file("app.py", default_timeout=30).run()
    next(r for r in app.radio if r.key == "journey").set_value(
        "Track or correct existing application"
    ).run()
    next(f for f in app.text_input if f.key == "resume_reference").set_value(
        pending.application_id
    )
    next(f for f in app.text_input if f.key == "resume_secret").set_value(token)
    button(app, "Open application").click().run()
    assert not app.exception
    assert not any(
        b.label in {"Prepare a corrected submission", "Retry Verification"}
        for b in app.button
    )
    assert not app.get("file_uploader")


def test_no_tax_anchor_conflict_requests_review(db, monkeypatch):
    monkeypatch.setenv("TAX_ANCHOR", "review")
    pending = submit("C1")
    assert pending.status == "PENDING"
    plan = issues.summary(pending.issues)
    assert plan["human_review"] and not plan["documents"]


def mixed_submission():
    """Combined evidence constructed in memory; fixtures remain untouched."""
    form = dict(
        CASES["C1"]["form_input"],
        account_number=CASES["A1"]["form_input"]["account_number"],
        ifsc=CASES["A1"]["form_input"]["ifsc"],
    )
    pdfs = files(CASES["C1"])
    keys = {
        "account_holder_name": "Account Holder Name",
        "bank_name": "Bank Name",
        "branch_name": "Branch Name",
        "account_number": "Account Number",
        "ifsc": "IFSC",
        "account_type": "Account Type",
    }
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text(
            (30, 40),
            "\n".join(f"{label}: {form[k]}" for k, label in keys.items()),
            fontsize=9,
        )
        pdfs[2] = pdf.tobytes()
    return form, pdfs


@pytest.mark.parametrize("invalid_contact", [False, True])
def test_multiple_issues_partial_correction_does_not_clear_bank_risk(
    db, invalid_contact
):
    submit("A1")
    form, pdfs = mixed_submission()
    if invalid_contact:
        form["email"] = "invalid"
    pending = run(form, pdfs, today=TODAY)
    expected = {"AWAITING_VENDOR_DOCUMENTS", "AWAITING_HUMAN_REVIEW"}
    if invalid_contact:
        expected.add("AWAITING_VENDOR_DETAILS")
    assert set(pending.resolution_categories) == expected
    corrected = run(
        dict(form, email=CASES["C1"]["form_input"]["email"]),
        [None, files(CASES["C2"])[1], None],
        application_id=pending.application_id,
        parent_version=1,
        today=TODAY,
    )
    assert corrected.status == "PENDING" and corrected.version == 2
    assert corrected.resolution_categories == ["AWAITING_HUMAN_REVIEW"]
    assert "SHARED_BANK_ACCOUNT" in corrected.reason_codes
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(1,)]
    current = state(db, pending.application_id)
    resolved = act(
        current,
        app=pending.application_id,
        action="resolve",
        evidence="Verified fictional treasury relationship",
    )
    assert resolved.status == "APPROVED" and resolved.version == 2


def test_review_resolution_does_not_clear_pan_and_expires_on_changed_bytes(db):
    submit("A1")
    form, pdfs = mixed_submission()
    pending = run(form, pdfs, today=TODAY)
    current = state(db, pending.application_id)
    resolved = act(
        current,
        app=pending.application_id,
        action="resolve",
        evidence="Scope-limited treasury confirmation",
    )
    assert (
        resolved.status == "PENDING"
        and "PAN_DOCUMENT_MISMATCH" in resolved.reason_codes
    )
    assert issues.summary(resolved.issues)["documents"] == [TYPES[1]]
    corrected = run(
        None,
        [None, files(CASES["C2"])[1], None],
        application_id=pending.application_id,
        parent_version=1,
        today=TODAY,
    )
    assert (
        corrected.status == "PENDING"
        and "SHARED_BANK_ACCOUNT" in corrected.reason_codes
    )
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(1,)]


def test_reviewer_pan_request_resolves_only_after_revalidation(db, monkeypatch):
    monkeypatch.setenv("TAX_ANCHOR", "review")
    pending = submit("C1")
    current = state(db, pending.application_id)
    requested = act(
        current,
        app=pending.application_id,
        action="request_correction",
        document=TYPES[1],
        instructions="Investigation identified the incorrect PAN; replace it.",
    )
    assert requested.status == "PENDING"
    same = run(
        None,
        [None] * 3,
        application_id=pending.application_id,
        parent_version=1,
        today=TODAY,
    )
    assert same.status == "PENDING" and any(
        i.resolution_owner == "VENDOR" and i.resolution_status == "OPEN"
        for i in same.issues
    )
    corrected = run(
        None,
        [None, files(CASES["C2"])[1], None],
        application_id=pending.application_id,
        parent_version=2,
        today=TODAY,
    )
    assert corrected.status == "APPROVED"


def test_clarification_returns_to_reviewer_without_auto_approval(db):
    submit("A1")
    pending = submit("D1")
    current = state(db, pending.application_id)
    requested = act(
        current,
        app=pending.application_id,
        action="request_correction",
        field="clarification",
        instructions="Explain the treasury arrangement.",
    )
    assert issues.summary(requested.issues)["fields"] == ["clarification"]
    assert not issues.summary(requested.issues)["documents"]
    form = dict(
        current["snapshot"]["form"],
        clarification="A fictional central treasury is used.",
    )
    answered = run(
        form,
        [None] * 3,
        application_id=pending.application_id,
        parent_version=1,
        today=TODAY,
    )
    assert (
        answered.status == "PENDING" and issues.summary(answered.issues)["human_review"]
    )
    assert not issues.summary(answered.issues)["fields"]


def test_reviewer_transaction_rollback_leaves_no_action(db):
    submit("A1")
    pending = submit("D1")
    current = state(db, pending.application_id)
    with closing(connect(db)) as con, con:
        con.execute(
            "CREATE TRIGGER stop_review BEFORE INSERT ON vendor_master BEGIN SELECT RAISE(ABORT,'test rollback'); END"
        )
    with pytest.raises(sqlite3.IntegrityError):
        act(
            current,
            app=pending.application_id,
            action="resolve",
            evidence="Synthetic evidence",
        )
    assert rows(db, "SELECT count(*) FROM runs") == [(2,)]
    assert rows(db, "SELECT count(*) FROM review_actions") == [(0,)]
    assert rows(db, "SELECT count(*) FROM notifications") == [(2,)]


def test_ui_correction_displays_only_pan_slot(db):
    preview = draft("C1")
    pending = portal.submit(preview, preview["form"], True)
    app = AppTest.from_file("app.py", default_timeout=30).run()
    next(r for r in app.radio if r.key == "journey").set_value(
        "Track or correct existing application"
    ).run()
    next(f for f in app.text_input if f.key == "resume_reference").set_value(
        pending.application_id
    )
    next(f for f in app.text_input if f.key == "resume_secret").set_value(
        preview["resume_token"]
    )
    button(app, "Open application").click().run()
    button(app, "Prepare a corrected submission").click().run()
    assert not app.exception
    assert [u.label for u in app.get("file_uploader")] == [
        "Company PAN — requested replacement"
    ]
    assert all(
        f.disabled
        for f in app.text_input
        if f.key
        and f.key.startswith("contact_")
        and f.key != "contact_correspondence_address"
    )


def test_ui_procurement_review_action(db):
    submit("A1")
    submit("D1")
    app = AppTest.from_file("app.py", default_timeout=30).run()
    next(r for r in app.radio if r.label == "Workspace").set_value(
        "Procurement dashboard"
    ).run()
    next(f for f in app.text_input if f.key == "procurement_code").set_value(CODE).run()
    assert not app.exception
    next(f for f in app.text_input if f.label == "Reviewer identity").set_value(
        "Synthetic reviewer"
    )
    next(f for f in app.text_area if f.label == "Reason and justification").set_value(
        "Investigation continues"
    )
    button(app, "Record reviewer action").click().run()
    assert not app.exception
    assert rows(db, "SELECT count(*) FROM review_actions") == [(1,)]
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(1,)]


def test_failure_classification_does_not_confuse_uncertainty_with_absence():
    uncertain = router.classified(
        Document(error="Unresolved fields", ambiguity={"pan": "missing"}), TYPES[1]
    )
    absent = router.classified(
        Document(error="Unresolved fields", ambiguity={"pan": "explicitly absent"}),
        TYPES[1],
    )
    assert (
        uncertain.failure_type == "UNCERTAIN"
        and absent.failure_type == "MISSING_INFORMATION"
    )


def test_explicit_absence_with_competing_value_is_conflict():
    from vendorguard.parser import parse

    text = "Corporate tax identity\nName of Company: Independent Example Private Limited\nPAN: Not supplied\nDate of Incorporation: 2020-01-01"
    absent = parse([text], "synthetic-hash")
    conflicting = parse([text + "\nPAN: ABCDE1234F"], "different-synthetic-hash")
    assert absent.ambiguity["pan"] == "explicitly absent"
    assert conflicting.ambiguity["pan"] == "conflicting candidates"
    assert not conflicting.fields["pan"]


def test_current_master_changes_invalidate_review_scope(db):
    approved = submit("A1")
    pending = submit("D1")
    current = state(db, pending.application_id)
    with closing(connect(db)) as con, con:
        before = reviewer.scope(
            con, pending.application_id, "SHARED_BANK_ACCOUNT", current["snapshot"]
        )
        # A changed master identity is relevant even when applicant facts are unchanged.
        con.execute(
            "UPDATE vendor_master SET pan=? WHERE run_id=?",
            ("OTHER1234X", approved.run_id),
        )
        after = reviewer.scope(
            con, pending.application_id, "SHARED_BANK_ACCOUNT", current["snapshot"]
        )
    assert before != after


def test_partial_prohibited_identity_needs_review_not_rejection(db):
    from vendorguard.database import add_prohibited

    form = CASES["A1"]["form_input"]
    add_prohibited(
        db,
        "Different Fictional Entity Private Limited",
        form["pan"],
        "different-tax-registration",
    )
    pending = submit("A1")
    assert pending.status == "PENDING"
    assert "PROHIBITED_IDENTITY_REVIEW" in pending.reason_codes
    assert not issues.summary(pending.issues)["documents"]
    current = state(db, pending.application_id)
    resolved = act(
        current,
        app=pending.application_id,
        action="resolve",
        evidence="Investigation establishes a different fictional registry identity",
    )
    assert resolved.status == "APPROVED"
    assert (
        next(r for r in resolved.rules if r.rule_id == "PROHIBITED_IDENTITY").result
        == "PASS"
    )
