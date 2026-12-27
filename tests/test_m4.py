import io
import json
import sqlite3
from contextlib import closing
import pytest
import pymupdf
from streamlit.testing.v1 import AppTest
from streamlit.delta_generator import DeltaGenerator
from vendorguard import portal, router
from vendorguard.access import authorize, digest, issue_existing
from vendorguard.contact import validate, mobile
from vendorguard.database import connect
from vendorguard.reporting import dashboard
from vendorguard.validators import normalize
from tests.test_m3 import CASES, files, rows
from tests.test_m2 import controlled


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "m4.db"
    monkeypatch.setenv("DB_PATH", str(path))
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setenv("PROCUREMENT_ACCESS_CODE", "internal-test-only")
    return path


def contact(cid="A1"):
    form = CASES[cid]["form_input"]
    return {k: form[k] for k in ("contact_person", "email", "product_category")} | {
        "phone_number": "9000000001",
        "correspondence_address": "",
    }


def draft(cid="A1", **kwargs):
    return portal.prepare(contact(cid), files(CASES[cid]), **kwargs)


@pytest.mark.parametrize(
    "value",
    [
        "9000000001",
        "+91 90000 00001",
        "91-9000000001",
        "0091 9000000001",
        "(900) 000-0001",
    ],
)
def test_mobile_normalization(value):
    assert mobile(value) == "+919000000001"


@pytest.mark.parametrize(
    "value",
    ["", "abc", "123", "5123456789", "+1 9000000001", "90000000012", "90000abc01"],
)
def test_invalid_mobile(value):
    with pytest.raises(ValueError):
        mobile(value)


@pytest.mark.parametrize(
    "value", ["", "abc", "a@@b.example", "a @b.example", "a..b@c.example"]
)
def test_invalid_email(value):
    assert "email" in validate(contact() | {"email": value})[1]


def test_contact_backend_blocks(db):
    with pytest.raises(ValueError):
        portal.prepare(contact() | {"phone_number": ""}, files(CASES["A1"]))
    assert not db.exists()
    review = draft()
    with pytest.raises(ValueError):
        portal.submit(review, review["form"] | {"email": "bad"}, True)
    assert rows(db, "SELECT count(*) FROM runs") == [(0,)]


def test_review_confirmation_and_evidence(db):
    review = draft()
    assert review["form"]["legal_name"] == CASES["A1"]["form_input"]["legal_name"]
    assert rows(db, "SELECT count(*) FROM runs") == [(0,)]
    with pytest.raises(ValueError):
        portal.submit(review, review["form"], False)
    with pytest.raises(ValueError):
        portal.submit(review, review["form"], "false")
    result = portal.submit(review, review["form"], True)
    assert result.status == "APPROVED"
    rules = {r.rule_id: r for r in result.rules}
    assert (
        rules["GST_NAME"].result == "NOT_APPLICABLE"
        and rules["GST_NAME"].basis == "same_document_source"
    )
    assert (
        rules["PAN_NAME"].result == "PASS" and rules["PAN_NAME"].basis == "independent"
    )
    assert rules["CROSS_GST_PAN_NAME"].result == "PASS"
    assert rules["CROSS_GST_BANK_NAME"].result == "PASS"
    package = portal.retrieve(result.application_id, review["resume_token"])
    snap = package["latest"]["snapshot"]
    assert snap["field_origins"]["legal_name"] == "gst_certificate.legal_name"
    assert snap["confirmation"]["mode"] == "document_first"
    assert all(d["preview_reused"] for d in snap["documents"])
    assert all(d["llm_calls"] == 0 for d in snap["documents"])
    assert review["resume_token"] not in json.dumps(snap)
    assert rows(db, "SELECT token_hash FROM application_access") == [
        (digest(review["resume_token"]),)
    ]
    assert package["notifications"][0]["channel"] == "in_app"


def test_corrections_separate_from_evidence(db):
    review = draft()
    changed = review["form"] | {"registered_address": "Other address"}
    result = portal.submit(review, changed, True)
    assert result.status == "PENDING" and "ADDRESS" in result.reason_codes
    snap = portal.retrieve(result.application_id, review["resume_token"])["latest"][
        "snapshot"
    ]
    assert (
        snap["vendor_corrections"]["registered_address"]["vendor_value"]
        == "Other address"
    )
    assert (
        snap["documents"][0]["fields"]["registered_address"]
        == CASES["A1"]["form_input"]["registered_address"]
    )


def test_formatting_edits_are_not_new_evidence(db):
    review = draft()
    changed = review["form"] | {"legal_name": review["form"]["legal_name"].upper()}
    result = portal.submit(review, changed, True)
    assert result.status == "APPROVED"
    assert (
        next(r for r in result.rules if r.rule_id == "GST_NAME").result
        == "NOT_APPLICABLE"
    )
    snap = portal.retrieve(result.application_id, review["resume_token"])["latest"][
        "snapshot"
    ]
    assert snap["field_origins"]["legal_name"] == "vendor_corrected"
    assert (
        snap["vendor_corrections"]["legal_name"]["vendor_value"]
        == changed["legal_name"]
    )


def test_independent_source_mismatch(db):
    pdfs = files(CASES["A1"])
    with pymupdf.open(stream=pdfs[1], filetype="pdf") as pdf:
        page = pdf[0]
        for rect in page.search_for(CASES["A1"]["form_input"]["legal_name"]):
            page.add_redact_annot(rect, fill=(1, 1, 1))
        page.apply_redactions()
        page.insert_text(
            (20, 150), "Legal name: Different Entity Private Limited", fontsize=9
        )
        pdfs[1] = pdf.tobytes()
    review = portal.prepare(contact(), pdfs)
    assert portal.submit(review, review["form"], True).status == "PENDING"


@pytest.mark.parametrize(
    "entity",
    ["Private Limited", "Pvt. Ltd.", "PRIVATE LIMITED COMPANY", "  Pvt   Ltd  "],
)
def test_entity_categories(entity):
    assert normalize("entity_type", entity) == "private limited company"
    assert normalize("legal_name", "North, Pvt. Ltd.") == normalize(
        "legal_name", "NORTH Private Limited"
    )


def test_resume_authorization(db):
    review = draft()
    result = portal.submit(review, review["form"], True)
    for reference, token in [
        (result.application_id, "wrong"),
        ("other", review["resume_token"]),
        (result.application_id, ""),
    ]:
        with pytest.raises(PermissionError):
            portal.retrieve(reference, token)
        with pytest.raises(PermissionError):
            portal.prepare(
                contact(), [None] * 3, application_id=reference, resume_token=token
            )
    package = portal.retrieve(result.application_id, review["resume_token"])
    assert len(package["history"]) == 1
    second = draft()
    with pytest.raises(PermissionError):
        authorize(db, result.application_id, second["resume_token"])


def test_pending_correction(db):
    review = draft("C1")
    c1 = portal.submit(review, review["form"], True)
    assert set(c1.reason_codes) == {
        "PAN_DOCUMENT_MISMATCH",
        "GSTIN_PAN_DOCUMENT_MISMATCH",
    }
    c2review = portal.prepare(
        contact("C1"),
        [None, files(CASES["C2"])[1], None],
        application_id=c1.application_id,
        resume_token=review["resume_token"],
    )
    assert [d["cache_hit"] for d in c2review["documents"]] == [True, False, True]
    c2 = portal.submit(c2review, c2review["form"], True)
    assert (
        c2.status == "APPROVED"
        and c2.version == 2
        and c2.application_id == c1.application_id
    )
    assert portal.submit(c2review, c2review["form"], True).replayed
    package = portal.retrieve(c1.application_id, review["resume_token"])
    assert len(package["history"]) == 2 and len(package["notifications"]) == 2
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(1,)]


def test_preview_binding(db, monkeypatch):
    review = draft()
    changed = review | {"files": [review["files"][0] + b"\n", *review["files"][1:]]}
    with pytest.raises(ValueError):
        portal.submit(changed, changed["form"], True)
    monkeypatch.setattr(router, "VERSION", "changed")
    with pytest.raises(ValueError):
        portal.submit(review, review["form"], True)
    assert rows(db, "SELECT count(*) FROM runs") == [(0,)]


def test_mobile_confirm_revalidation(db):
    review = draft()
    with pytest.raises(ValueError):
        portal.submit(review, review["form"] | {"phone_number": "bad"}, True)


def test_dashboard_denominators_and_telemetry(db):
    reviews = {}
    results = {}
    for cid in ("A1", "B1", "C1", "C2", "D1"):
        if cid == "C2":
            review = portal.prepare(
                contact("C1"),
                [None, files(CASES[cid])[1], None],
                application_id=results["C1"].application_id,
                resume_token=reviews["C1"]["resume_token"],
                client=controlled,
            )
        else:
            review = draft(cid, client=controlled)
        result = portal.submit(review, review["form"], True, client=controlled)
        reviews[cid] = review
        results[cid] = result
        if cid == "C1":
            assert dashboard("internal-test-only")["pending_corrections"] == 1
    data = dashboard("internal-test-only")
    assert data["total"] == 4 and data["run_count"] == 5
    assert data["counts"] == {"APPROVED": 3, "PENDING": 1}
    assert (
        data["approval_rate"] == 0.75
        and data["high_risk"] == 1
        and data["pending_corrections"] == 0
    )
    assert data["llm_calls"] == 1 and data["preview_count"] == 5
    assert data["cache_hits"] == 2 and data["extraction_events"] == 15
    assert data["input_tokens"] is None and data["calls_without_usage"] == 1
    assert data["median_ms"] is not None and data["median_ms"] >= 0
    assert data["failures"]["SHARED_BANK_ACCOUNT"] == 1
    assert "PAN_DOCUMENT_MISMATCH" not in data["failures"]
    with pytest.raises(PermissionError):
        dashboard("invalid")


def test_b1_preview_reuse(db):
    review = draft("B1", client=controlled)
    assert review["documents"][2]["llm_calls"] == 1
    result = portal.submit(review, review["form"], True, client=controlled)
    assert result.status == "APPROVED"
    assert portal.submit(review, review["form"], True, client=controlled).replayed
    data = dashboard("internal-test-only")
    assert (
        data["llm_calls"] == 1 and data["preview_count"] == 1 and data["run_count"] == 1
    )


def test_empty_dashboard_and_legacy_recovery(db):
    assert dashboard("internal-test-only")["approval_rate"] is None
    from vendorguard.workflow import run

    result = run(CASES["A1"]["form_input"], files(CASES["A1"]))
    with pytest.raises(PermissionError):
        portal.retrieve(result.application_id, "unknown")
    token = issue_existing(db, result.application_id)
    assert (
        portal.retrieve(result.application_id, token)["latest"]["status"] == "APPROVED"
    )


def test_portal_rollback(db):
    review = draft()
    with closing(connect(db)) as con, con:
        con.execute(
            "CREATE TRIGGER stop BEFORE INSERT ON vendor_master BEGIN SELECT RAISE(ABORT,'stop'); END"
        )
    with pytest.raises(sqlite3.Error):
        portal.submit(review, review["form"], True)
    assert rows(db, "SELECT count(*) FROM application_access") == [(0,)]
    assert rows(db, "SELECT run_id FROM review_previews") == [(None,)]
    assert rows(db, "SELECT count(*) FROM runs") == [(0,)]


def button(app, label):
    return next(b for b in app.button if b.label == label)


def upload_mock(monkeypatch, uploaded):
    def uploader(self, label, **kwargs):
        kind = next(
            k
            for k in ("gst_certificate", "pan_document", "bank_verification")
            if k in kwargs["key"]
        )
        return io.BytesIO(uploaded[kind]) if uploaded.get(kind) else None

    monkeypatch.setattr(DeltaGenerator, "file_uploader", uploader)


def ui_extract(app, cid="A1"):
    for field in app.text_input:
        if field.key.startswith("contact_"):
            field.set_value(contact(cid)[field.key[len("contact_") :]])
    button(app, "Extract documents").click().run()
    assert not app.exception
    return app


def ui_confirm(app):
    next(c for c in app.checkbox if c.label.startswith("I have reviewed")).check().run()
    button(app, "Confirm and verify").click().run()
    assert not app.exception
    return app


def check_ui_invalid_contact(db):
    app = AppTest.from_file("app.py", default_timeout=30).run()
    button(app, "Extract documents").click().run()
    assert not app.exception and app.error
    assert not db.exists()


def check_ui_repeat(db, monkeypatch):
    uploaded = dict(
        zip(
            ("gst_certificate", "pan_document", "bank_verification"), files(CASES["A1"])
        )
    )
    upload_mock(monkeypatch, uploaded)
    app = AppTest.from_file("app.py", default_timeout=30).run()
    ui_extract(app)
    ui_confirm(app)
    assert app.success
    assert not any(b.label == "Confirm and verify" for b in app.button)
    button(app, "Track this application").click().run()
    assert not app.exception and rows(db, "SELECT count(*) FROM runs") == [(1,)]


def check_ui_correction(db, monkeypatch):
    uploaded = dict(
        zip(
            ("gst_certificate", "pan_document", "bank_verification"), files(CASES["C1"])
        )
    )
    upload_mock(monkeypatch, uploaded)
    app = AppTest.from_file("app.py", default_timeout=30).run()
    ui_extract(app, "C1")
    ui_confirm(app)
    result, token = app.session_state["last_vendor_result"]
    next(r for r in app.radio if r.key == "journey").set_value(
        "Track or correct existing application"
    ).run()
    next(f for f in app.text_input if f.key == "resume_reference").set_value(
        result.application_id
    )
    next(f for f in app.text_input if f.key == "resume_secret").set_value(token)
    button(app, "Open application").click().run()
    assert not app.exception
    uploaded.clear()
    uploaded["pan_document"] = files(CASES["C2"])[1]
    button(app, "Prepare a corrected submission").click().run()
    button(app, "Extract documents").click().run()
    ui_confirm(app)
    assert app.success
    assert rows(
        db, "SELECT application_id,version,status FROM runs ORDER BY version"
    ) == [(result.application_id, 1, "PENDING"), (result.application_id, 2, "APPROVED")]


def test_ui_dashboard_gate(db):
    app = AppTest.from_file("app.py", default_timeout=30).run()
    next(r for r in app.radio if r.label == "Workspace").set_value(
        "Procurement dashboard"
    ).run()
    assert not app.metric
    next(f for f in app.text_input if f.key == "procurement_code").set_value(
        "internal-test-only"
    ).run()
    assert not app.exception and app.metric[0].value == "0"


@pytest.mark.parametrize("cid", ["A1", "C1"])
def test_ui_dashboard_nonempty(db, cid):
    review = draft(cid)
    portal.submit(review, review["form"], True)
    app = AppTest.from_file("app.py", default_timeout=30).run()
    next(r for r in app.radio if r.label == "Workspace").set_value(
        "Procurement dashboard"
    ).run()
    next(f for f in app.text_input if f.key == "procurement_code").set_value(
        "internal-test-only"
    ).run()
    assert not app.exception and app.metric[0].value == "1"
    assert any(
        m.label == "Approval rate" and m.value == ("100.0%" if cid == "A1" else "0.0%")
        for m in app.metric
    )


def test_sample_confinement():
    from vendorguard import samples

    examples = samples.options()
    assert len(examples) == 4
    assert all("expected_decision" not in example for example in examples)
    assert len(samples.documents(examples[0])) == 3
    with pytest.raises(ValueError):
        samples.documents({"documents": ["../../.env"]})


def test_ui_sample_flow(db):
    app = AppTest.from_file("app.py", default_timeout=30).run()
    next(r for r in app.radio if r.key == "document_source").set_value(
        "Synthetic samples"
    ).run()
    button(app, "Fill sample contact details").click().run()
    next(f for f in app.text_input if f.key == "contact_phone_number").set_value(
        "9000000001"
    )
    button(app, "Extract documents").click().run()
    ui_confirm(app)
    assert app.success and not app.exception


def test_preview_evidence_not_overwritten(db):
    review = draft()
    # Simulate an erroneous UI/client change to displayed draft evidence.
    review["documents"][0]["fields"]["legal_name"] = "Different Company"
    result = portal.submit(review, review["form"], True)
    original = portal.retrieve(result.application_id, review["resume_token"])["latest"][
        "snapshot"
    ]["documents"][0]["fields"]["legal_name"]
    assert original == CASES["A1"]["form_input"]["legal_name"]


def test_ui_changed_upload_requires_review(db, monkeypatch):
    uploaded = dict(
        zip(
            ("gst_certificate", "pan_document", "bank_verification"), files(CASES["A1"])
        )
    )
    upload_mock(monkeypatch, uploaded)
    app = AppTest.from_file("app.py", default_timeout=30).run()
    ui_extract(app)
    assert "active_draft" in app.session_state
    uploaded["pan_document"] += b"\n"
    app.run()
    assert "active_draft" not in app.session_state


def test_internal_recovery_requires_code(db):
    from vendorguard.reporting import recover_resume

    review = draft()
    result = portal.submit(review, review["form"], True)
    with pytest.raises(PermissionError):
        recover_resume("wrong", result.application_id)
    token = recover_resume("internal-test-only", result.application_id)
    with pytest.raises(PermissionError):
        portal.retrieve(result.application_id, review["resume_token"])
    assert (
        portal.retrieve(result.application_id, token)["latest"]["status"] == "APPROVED"
    )
