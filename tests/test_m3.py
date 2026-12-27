import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from pathlib import Path
from threading import Barrier
import pytest
from streamlit.testing.v1 import AppTest
from vendorguard.workflow import run, POLICY_VERSION
from vendorguard.database import LEGACY as SCHEMA
from vendorguard.database import initialize, connect, add_prohibited, prior
from vendorguard import workflow, router
from vendorguard.validators import decide, MANDATORY, gst_valid
from vendorguard.schemas import RuleResult
from tests.test_m2 import controlled

ROOT = Path(__file__).parent / "fixtures/vendorguard_test_dataset"
DATA = json.loads((ROOT / "ground_truth.json").read_text())
CASES = {c["case_id"]: c for c in DATA["cases"]}
TODAY = date(2026, 12, 27)


def files(case):
    return [
        (ROOT / DATA["documents"][k]["path"]).read_bytes() for k in case["document_ids"]
    ]


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "m3.db"
    monkeypatch.setenv("DB_PATH", str(path))
    monkeypatch.setenv("LLM_ENABLED", "false")
    return path


def submit(cid="A1", **kwargs):
    case = CASES[cid]
    return run(case["form_input"], files(case), today=TODAY, **kwargs)


def rows(db, sql, args=()):
    with closing(connect(db)) as con:
        return con.execute(sql, args).fetchall()


def snap(db, run_id):
    return json.loads(
        rows(db, "SELECT snapshot FROM runs WHERE run_id=?", (run_id,))[0][0]
    )


def test_ordered(db):
    results = {}
    for cid in DATA["execution_order"]:
        if cid == "C2":
            result = run(
                None,
                [None, files(CASES[cid])[1], None],
                today=TODAY,
                application_id=results["C1"].application_id,
                parent_version=1,
                submission_id=cid,
                client=controlled,
            )
        else:
            result = submit(cid, client=controlled, submission_id=cid)
        case = CASES[cid]
        assert result.status == case["expected_decision"]
        assert set(case["expected_reason_codes"]) == set(result.reason_codes)
        results[cid] = result
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(3,)]
    assert rows(db, "SELECT count(*) FROM runs") == [(5,)]
    assert rows(db, "SELECT count(*) FROM applications") == [(4,)]
    assert rows(db, "SELECT count(*) FROM application_versions") == [(5,)]
    assert rows(db, "SELECT count(*) FROM notifications") == [(5,)]
    assert results["C1"].application_id == results["C2"].application_id
    assert [results[c].version for c in ("C1", "C2")] == [1, 2]
    assert results["C1"].run_id != results["C2"].run_id
    assert "corrected corporate PAN" in results["C1"].message
    assert results["D1"].review_type == "HIGH_RISK_MANUAL_REVIEW"
    assert CASES["A1"]["form_input"]["legal_name"] not in results["D1"].message
    assert CASES["A1"]["form_input"]["account_number"] not in results["D1"].message
    assert not any(d["llm_calls"] for d in snap(db, results["A1"].run_id)["documents"])
    assert snap(db, results["B1"].run_id)["documents"][2]["llm_calls"] == 1
    assert [d["cache_hit"] for d in snap(db, results["C2"].run_id)["documents"]] == [
        True,
        False,
        True,
    ]
    assert rows(db, "SELECT DISTINCT policy FROM runs") == [(POLICY_VERSION,)]
    assert rows(db, "PRAGMA foreign_key_check") == []
    with closing(connect(db)) as con, con:
        for table in (
            "runs",
            "application_versions",
            "version_documents",
            "notifications",
        ):
            with pytest.raises(sqlite3.IntegrityError):
                con.execute(f"DELETE FROM {table}")
    assert (
        results["C1"].message
        == rows(
            db,
            "SELECT message FROM notifications WHERE run_id=?",
            (results["C1"].run_id,),
        )[0][0]
    )


def test_idempotency(db):
    original = submit(submission_id="retry")
    replay = submit(submission_id="retry")
    assert replay.replayed and replay.run_id == original.run_id
    assert (
        replay.application_id == original.application_id and replay.status == "APPROVED"
    )
    assert rows(db, "SELECT count(*) FROM runs") == [(1,)]
    with pytest.raises(ValueError):
        run(
            CASES["A1"]["form_input"] | {"email": "different@example.com"},
            files(CASES["A1"]),
            submission_id="retry",
        )
    assert submit(submission_id="new").status == "PENDING"
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(1,)]


def test_rejected_and_precedence(db):
    form = CASES["A1"]["form_input"]
    add_prohibited(db, form["legal_name"], form["pan"], form["gstin"])
    rejected = run(form | {"email": ""}, files(CASES["A1"]), today=TODAY)
    assert (
        rejected.status == "REJECTED" and "PROHIBITED_IDENTITY" in rejected.reason_codes
    )
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(0,)]
    unknown = run(form | {"pan": "ABCCT1234A"}, files(CASES["A1"]), today=TODAY)
    assert unknown.status == "PENDING"
    assert not any(
        r.result == "FAIL" and r.rule_id == "PROHIBITED_IDENTITY" for r in unknown.rules
    )
    no_evidence = run(form, [b"", b"", b""], today=TODAY)
    assert no_evidence.status == "PENDING"


def test_d1_without_a1(db):
    assert submit("D1").status == "APPROVED"


def test_same_pan_multi_gst(db):
    submit()
    # Another valid GST registration under the same PAN, not a duplicate GSTIN.
    form = CASES["A1"]["form_input"].copy()
    gst_base = form["gstin"][:12] + "2Z"
    value = next(
        gst_base + c
        for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        if gst_valid(gst_base + c)
    )
    import pymupdf

    pdfs = files(CASES["A1"])
    with pymupdf.open(stream=pdfs[0], filetype="pdf") as pdf:
        for page in pdf:
            for rect in page.search_for(form["gstin"]):
                page.add_redact_annot(rect, fill=(1, 1, 1))
            page.apply_redactions()
        page = pdf[0]
        page.insert_text((46, 145), "GSTIN: " + value)
        pdfs[0] = pdf.tobytes()
    form["gstin"] = value
    result = run(form, pdfs, today=TODAY)
    assert result.status == "PENDING"
    assert "PAN_MULTIPLE_GSTIN" in result.reason_codes
    assert "DUPLICATE_GSTIN" not in result.reason_codes
    assert "fraud" not in result.message.lower()


def test_policy_change_reextract(db, monkeypatch):
    c1 = submit("C1")
    monkeypatch.setattr(router, "VERSION", "new-extractor")
    result = run(
        None,
        [None, files(CASES["C2"])[1], None],
        application_id=c1.application_id,
        parent_version=1,
        today=TODAY,
    )
    assert result.status == "APPROVED"
    assert not any(d["cache_hit"] for d in snap(db, result.run_id)["documents"])


def test_legacy_no_pdf(db):
    with closing(sqlite3.connect(db)) as con, con:
        con.executescript(SCHEMA)
        con.execute(
            "INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                "old",
                "legacy",
                1,
                "2026-01-01",
                "2026-01-01",
                "m1.1",
                "completed",
                "PENDING",
                json.dumps({"form": CASES["C1"]["form_input"]}),
                "[]",
                "old",
            ),
        )
    initialize(db)
    initialize(db)
    result = run(
        None,
        [None, files(CASES["C2"])[1], None],
        application_id="legacy",
        parent_version=1,
        today=TODAY,
    )
    assert result.status == "PENDING"
    assert "re-upload" in next(
        r.explanation for r in result.rules if r.rule_id == "gst_certificate"
    )
    assert rows(db, "SELECT message FROM runs WHERE run_id='old'") == [("old",)]


def test_rollback_and_sanitized_audit(db):
    initialize(db)
    with closing(connect(db)) as con, con:
        con.execute(
            "CREATE TRIGGER fail_master BEFORE INSERT ON vendor_master BEGIN SELECT RAISE(ABORT,'secret payload'); END"
        )
    with pytest.raises(sqlite3.Error):
        submit(submission_id="retry")
    for table in (
        "runs",
        "applications",
        "application_versions",
        "version_documents",
        "notifications",
        "submissions",
        "vendor_master",
    ):
        assert rows(db, f"SELECT count(*) FROM {table}") == [(0,)]
    failures = rows(db, "SELECT error_category FROM technical_failures")
    assert failures == [("IntegrityError",)]


@pytest.mark.parametrize("same_token", [True, False])
def test_concurrent(db, monkeypatch, same_token):
    initialize(db)
    barrier = Barrier(2)
    original = workflow.screen
    # Synchronize before final transaction; never wait inside SQLite's write lock.
    original_structure = workflow.structure

    def synchronize(*args):
        result = original_structure(*args)
        barrier.wait(timeout=20)
        return result

    monkeypatch.setattr(workflow, "structure", synchronize)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(
                submit, submission_id="same" if same_token else f"submission-{i}"
            )
            for i in range(2)
        ]
        results = [f.result() for f in futures]
    assert original is workflow.screen
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(1,)]
    assert rows(db, "SELECT count(*) FROM runs") == [(1 if same_token else 2,)]
    assert sorted(r.status for r in results) == (
        ["APPROVED", "APPROVED"] if same_token else ["APPROVED", "PENDING"]
    )


def test_parent_conflict_and_replay(db):
    c1 = submit("C1")
    args = dict(
        application_id=c1.application_id,
        parent_version=1,
        submission_id="correction",
        today=TODAY,
    )
    c2 = run(None, [None, files(CASES["C2"])[1], None], **args)
    assert run(None, [None, files(CASES["C2"])[1], None], **args).run_id == c2.run_id
    with pytest.raises(ValueError):
        run(
            None,
            [None, files(CASES["C2"])[1], None],
            application_id=c1.application_id,
            parent_version=1,
            today=TODAY,
        )
    assert prior(db, c1.application_id, 1)[0] == CASES["C1"]["form_input"]


def test_same_app_master_update(db):
    a1 = submit()
    updated = run(
        None,
        [None, None, None],
        application_id=a1.application_id,
        parent_version=1,
        today=TODAY,
    )
    assert updated.status == "APPROVED" and updated.vendor_id == a1.vendor_id
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(1,)]
    assert rows(db, "SELECT count(*) FROM runs") == [(2,)]


def test_decision_completeness():
    def check(code, result="PASS", severity="info"):
        return RuleResult(
            rule_id=code,
            stage="test",
            result=result,
            severity=severity,
            evidence="",
            explanation="",
            required_action="",
        )

    complete = [check(code) for code in MANDATORY]
    assert decide(complete) == "APPROVED"
    assert decide(complete[:-1]) == "PENDING"
    assert decide(complete + [complete[0]]) == "PENDING"
    assert (
        decide(
            [
                check(r.rule_id, "NOT_APPLICABLE")
                if r.rule_id == "PAN_DOCUMENT_MISMATCH"
                else r
                for r in complete
            ]
        )
        == "PENDING"
    )
    assert (
        decide(
            [
                check(r.rule_id, "FAIL", "blocking")
                if r.rule_id == "PROHIBITED_IDENTITY"
                else r
                for r in complete
            ]
        )
        == "REJECTED"
    )


def test_ui_repeat(db):
    app = AppTest.from_file("app.py", default_timeout=30).run()
    app.button[0].click().run()
    app.button[0].click().run()
    assert not app.exception
    assert rows(db, "SELECT count(*) FROM runs") == [(1,)]


def test_ui_correction(db, monkeypatch):
    import io
    from streamlit.delta_generator import DeltaGenerator

    uploaded = dict(
        zip(
            ("gst_certificate", "pan_document", "bank_verification"), files(CASES["C1"])
        )
    )
    monkeypatch.setattr(
        DeltaGenerator,
        "file_uploader",
        lambda self, label, **kw: io.BytesIO(uploaded[kw["key"]])
        if uploaded.get(kw["key"])
        else None,
    )
    app = AppTest.from_file("app.py", default_timeout=30).run()
    for field in app.text_input:
        field.set_value(CASES["C1"]["form_input"][field.key] or "")
    app.button[0].click().run()
    assert not app.exception
    app_id = rows(db, "SELECT application_id FROM applications")[0][0]
    app.checkbox[0].check().run()
    next(f for f in app.text_input if f.key == "correction_id").set_value(app_id)
    next(b for b in app.button if b.label == "Load latest submission").click().run()
    assert not app.exception
    uploaded.clear()
    uploaded["pan_document"] = files(CASES["C2"])[1]
    app.run()
    next(b for b in app.button if b.label == "Verify vendor").click().run()
    assert not app.exception and app.success
    assert rows(
        db, "SELECT application_id,version,status FROM runs ORDER BY version"
    ) == [(app_id, 1, "PENDING"), (app_id, 2, "APPROVED")]
    next(b for b in app.button if b.label == "Verify vendor").click().run()
    assert not app.exception and rows(db, "SELECT count(*) FROM runs") == [(2,)]


def test_concurrent_corrections(db, monkeypatch):
    c1 = submit("C1")
    barrier = Barrier(2)
    original = workflow.structure

    def synchronize(*args):
        result = original(*args)
        barrier.wait(timeout=20)
        return result

    monkeypatch.setattr(workflow, "structure", synchronize)

    def correction(token):
        try:
            return run(
                None,
                [None, files(CASES["C2"])[1], None],
                application_id=c1.application_id,
                parent_version=1,
                submission_id=token,
                today=TODAY,
            )
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(correction, ["one", "two"]))
    assert sum(r is not None and r.status == "APPROVED" for r in results) == 1
    assert rows(db, "SELECT count(*) FROM runs") == [(2,)]
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(1,)]


def test_independent_policy_seed(db):
    import pymupdf

    form = dict(CASES["A1"]["form_input"])
    form.update(
        legal_name="Example Internal Policy Demo Private Limited",
        trade_name=None,
        pan="DEMCO1234X",
        registered_address="10 Example Road",
        account_holder_name="Example Internal Policy Demo Private Limited",
        account_number="000000000900",
        ifsc="TEST0000900",
        date_of_incorporation="2019-01-01",
    )
    base = "36" + form["pan"] + "1Z"
    form["gstin"] = next(
        base + c for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ" if gst_valid(base + c)
    )
    texts = [
        "GSTIN: "
        + form["gstin"]
        + "\nLegal Name: "
        + form["legal_name"]
        + "\nConstitution of Business: Private Limited Company\nRegistered Address: 10 Example Road\nRegistration Type: Regular\nValid From: 2022-01-01\nIssue Date: 2022-01-01",
        "PAN: "
        + form["pan"]
        + "\nName of Company: "
        + form["legal_name"]
        + "\nDate of Incorporation: 2019-01-01",
        "Account Holder Name: "
        + form["legal_name"]
        + "\nBank Name: "
        + form["bank_name"]
        + "\nBranch Name: "
        + form["branch_name"]
        + "\nAccount Number: 000000000900\nIFSC: TEST0000900\nAccount Type: Current",
    ]
    pdfs = []
    for text in texts:
        with pymupdf.open() as pdf:
            page = pdf.new_page()
            page.insert_text((30, 40), text, fontsize=9)
            pdfs.append(pdf.tobytes())
    add_prohibited(db, form["legal_name"], form["pan"], form["gstin"])
    result = run(form, pdfs, today=TODAY)
    assert result.status == "REJECTED" and result.reason_codes == [
        "PROHIBITED_IDENTITY"
    ]
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(0,)]
