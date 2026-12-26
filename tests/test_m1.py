import json
import sqlite3
from datetime import date
from pathlib import Path

import pytest
import pymupdf
from streamlit.testing.v1 import AppTest
from vendorguard.workflow import run
from vendorguard.validators import gst_valid, decide, normalize
from vendorguard.parser import extract

ROOT = Path(__file__).parent / "fixtures/vendorguard_test_dataset"
DATA = json.loads((ROOT / "ground_truth.json").read_text())
CASE = DATA["cases"][0]
DOCS = [DATA["documents"][key] for key in CASE["document_ids"]]
FILES = [(ROOT / doc["path"]).read_bytes() for doc in DOCS]
TODAY = date(2026, 12, 26)


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setenv("DB_PATH", str(path))
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    return path


def submit(**changes):
    return run(CASE["form_input"] | changes, FILES, today=TODAY)


@pytest.mark.parametrize("index", range(3))
def test_fields(index):
    doc = extract(FILES[index])
    assert doc.fields == DOCS[index]["expected_extraction"]
    assert doc.digest == DOCS[index]["sha256"]
    assert doc.pages


def test_a1(db):
    events = []
    result = run(CASE["form_input"], FILES, events.append, TODAY)
    assert result.status == CASE["expected_decision"]
    assert len(events) >= 8
    assert submit().status == "PENDING"
    with sqlite3.connect(db) as con:
        assert con.execute("select account_number from vendor_master").fetchall() == [
            (CASE["form_input"]["account_number"],)
        ]
        assert con.execute("select count(*) from runs").fetchone() == (2,)


@pytest.mark.parametrize(
    "field,value",
    [
        ("email", "bad"),
        ("phone_number", "xx"),
        ("contact_person", " "),
        ("pan", "ABCDE0001A"),
        ("gstin", "99ABCDE0001A0ZZ"),
        ("ifsc", "TEST1000101"),
        ("account_number", "101"),
        ("account_number", "000000000102"),
        ("account_number", "00000000010A"),
        ("date_of_incorporation", "2030-01-01"),
        ("legal_name", "Asterforge Demo Component Private Limited"),
        ("trade_name", "other"),
        ("entity_type", "LLP"),
        ("branch_name", "Different"),
    ],
)
def test_invalid(db, field, value):
    result = submit(**{field: value})
    assert result.status == "PENDING"
    with sqlite3.connect(db) as con:
        assert not con.execute("select * from vendor_master").fetchall()


def test_rules(db):
    gst = CASE["form_input"]["gstin"]
    assert gst_valid(gst) and not gst_valid(gst[:-1] + "0")
    assert normalize("legal_name", "X Pvt. LTD") == normalize(
        "legal_name", "x private limited"
    )
    assert submit(pan=CASE["form_input"]["pan"].lower()).status == "APPROVED"
    assert decide([]) == "PENDING"


@pytest.mark.parametrize(
    "bad",
    [b"", b"%PDF-broken", FILES[1], b"%PDF-" + b"x" * 5300000],
    ids=["empty", "corrupt", "wrong-type", "oversized"],
)
def test_bad_pdf(db, bad):
    assert run(CASE["form_input"], [bad, *FILES[1:]], today=TODAY).status == "PENDING"


def test_blank_encrypted_conflicting(db):
    with pymupdf.open() as pdf:
        pdf.new_page()
        assert extract(pdf.tobytes()).error
        assert extract(
            pdf.tobytes(
                encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="test", owner_pw="owner"
            )
        ).error
    with pymupdf.open(stream=FILES[1], filetype="pdf") as pdf:
        pdf[0].insert_text((30, pdf[0].rect.height - 40), "PAN: ABCCT1234A")
        assert "PAN: ABCCT1234A" in pdf[0].get_text()
        assert (
            run(
                CASE["form_input"], [FILES[0], pdf.tobytes(), FILES[2]], today=TODAY
            ).status
            == "PENDING"
        )


def test_rollback(db):
    submit(email="bad")
    with sqlite3.connect(db) as con:
        con.execute(
            "create trigger stop before insert on vendor_master begin select raise(abort,'test'); end"
        )
    with pytest.raises(sqlite3.Error):
        submit()
    with sqlite3.connect(db) as con:
        assert con.execute("select count(*) from runs").fetchone() == (1,)


def test_ui(db):
    app = AppTest.from_file("app.py", default_timeout=30).run()
    assert not app.exception
    app.button[0].click().run()
    assert not app.exception
    with sqlite3.connect(db) as con:
        assert con.execute("select status from runs").fetchone() == ("PENDING",)
