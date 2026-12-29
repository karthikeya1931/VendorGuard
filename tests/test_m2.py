import json
import sqlite3
from datetime import date
from pathlib import Path
from urllib.error import HTTPError
import pytest
import pymupdf
from vendorguard import router
from vendorguard.parser import parse, extract, LABELS
from vendorguard.workflow import run

ROOT = Path(__file__).parent / "fixtures/vendorguard_test_dataset"
DATA = json.loads((ROOT / "ground_truth.json").read_text())
CASE = DATA["cases"][1]
PDFS = [
    (ROOT / DATA["documents"][k]["path"]).read_bytes() for k in CASE["document_ids"]
]
TODAY = date(2026, 12, 26)


@pytest.fixture
def db(monkeypatch, tmp_path):
    path = tmp_path / "test.db"
    monkeypatch.setenv("DB_PATH", str(path))
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("LLM_ENABLED", "false")
    return path


def snapshot(db):
    with sqlite3.connect(db) as con:
        return json.loads(
            con.execute(
                "select snapshot from runs order by rowid desc limit 1"
            ).fetchone()[0]
        )["documents"]


def submit(client=None):
    return run(CASE["form_input"], PDFS, today=TODAY, client=client)


def controlled(payload, timeout):
    request = json.loads(payload["messages"][1]["content"])
    assert "form" not in request and "certification_date" not in request["fields"]
    assert request["fields"] and set(request["fields"]) <= {
        "account_holder_name",
        "bank_name",
        "branch_name",
        "account_number",
        "ifsc",
        "account_type",
    }
    expected = DATA["documents"][CASE["document_ids"][2]]["expected_extraction"]
    text = " ".join(request["pages"]["1"].split())
    claims = []
    for key in request["fields"]:
        value = expected[key]
        if key == "account_type":
            value = value.lower()
        i = text.index(value)
        quote = text[max(0, i - 35) : i + len(value) + 23]
        claims.append(dict(field=key, value=value, page=1, quote=quote))
    body = {"claims": claims}
    return {"choices": [{"message": {"content": json.dumps(body)}}]}


def test_b1_and_recheck(db, monkeypatch):
    assert submit(controlled).status == "APPROVED"
    docs = snapshot(db)
    assert [d["llm_calls"] for d in docs] == [0, 0, 1]
    assert docs[-1]["strategies"]["account_number"] == "semantic"
    assert submit(controlled).status == "PENDING"
    assert all(d["cache_hit"] and not d["llm_calls"] for d in snapshot(db))
    monkeypatch.setattr(router, "VERSION", "new")
    submit(controlled)
    assert not any(d["cache_hit"] for d in snapshot(db))


def test_offline(db):
    assert submit().status == "PENDING"
    assert "unavailable" in snapshot(db)[-1]["error"]


@pytest.mark.parametrize(
    "case,calls",
    [
        ("timeout", 2),
        ("credentials", 1),
        ("rate", 2),
        ("unsupported", 1),
        ("empty", 1),
        ("overwrite", 1),
        ("page", 1),
    ],
)
def test_no_unverified_cache(db, case, calls):
    def fake(payload, timeout):
        if case == "timeout":
            raise TimeoutError()
        if case in {"credentials", "rate"}:
            raise HTTPError("", 401 if case == "credentials" else 429, "", {}, None)
        if case == "empty":
            return {}
        response = controlled(payload, timeout)
        message = response["choices"][0]["message"]
        obj = json.loads(message["content"])
        obj["claims"][0].update(
            {
                "unsupported": {"quote": "invented"},
                "overwrite": {"field": "certification_date"},
                "page": {"page": 77},
            }[case]
        )
        message["content"] = json.dumps(obj)
        return response

    for _ in range(2):
        assert submit(fake).status == "PENDING"
        doc = snapshot(db)[-1]
        assert not doc["cache_hit"] and doc["llm_calls"] == calls


def test_custom_reordered(monkeypatch):
    monkeypatch.setitem(LABELS, "incorporation recorded", "date_of_incorporation")
    doc = parse(
        [
            "Corporate name = Orchid Works Private Limited\nIncorporation recorded: 04-03-2012\nReference: ABCCT9999X\nPAN: ABCCT1234A\nPAN: ABCCT1234A"
        ],
        "",
    )
    assert not doc.error and doc.candidate_counts["pan"] == 2
    assert doc.fields["date_of_incorporation"] == "2012-03-04"


def test_wrapped_address():
    doc = parse(
        [
            "GSTIN: 36AAAAC1234F1Z2\nPrincipal business address:\n11, Maple Estate,\nRiver Road,\nSouth Wing\nRegistration Type: Regular"
        ],
        "",
    )
    assert (
        doc.fields["registered_address"] == "11, Maple Estate, River Road, South Wing"
    )


def test_conflict_never_delegated(db):
    with pymupdf.open(stream=PDFS[1], filetype="pdf") as pdf:
        pdf[0].insert_text((15, 230), "PAN: ABCCT1234A")
        doc = router.route(
            pdf.tobytes(),
            "pan_document",
            db,
            router.Settings(),
            lambda *_: pytest.fail("conflict"),
            [2],
        )
    assert doc.ambiguity["pan"] == "conflicting candidates" and not doc.fields["pan"]


def test_unseen_columns():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        for x, y, text in [
            (320, 120, "09/03/2010"),
            (30, 120, "ABCCT1234A"),
            (320, 90, "Incorporation date"),
            (30, 90, "PAN"),
            (30, 180, "Registered company name: Orchid Tools Private Limited"),
        ]:
            page.insert_text((x, y), text)
        doc = extract(pdf.tobytes())
    assert not doc.error and doc.fields["pan"] == "ABCCT1234A"
    assert doc.fields["date_of_incorporation"] == "2010-03-09"


@pytest.mark.parametrize("extra", ["", " Another account: 998877665544"])
def test_ambiguous_role(extra):
    from vendorguard.semantic import assist, Settings

    pages = [
        "Account holder: North Ltd\nBank name: Example Bank\nBranch: Central\nAccount number: The account is 001122334455."
        + extra
        + "\nIFSC: TEST0123456\nAccount type: Current"
    ]
    doc = parse(pages, "")
    assert doc.ambiguity == {
        "account_number": "conflicting candidates" if extra else "ambiguous context"
    }

    def client(payload, timeout):
        assert json.loads(payload["messages"][1]["content"])["fields"] == [
            "account_number"
        ]
        claim = dict(
            field="account_number",
            page=1,
            value="001122334455",
            quote="The account is 001122334455.",
        )
        return {"choices": [{"message": {"content": json.dumps({"claims": [claim]})}}]}

    assist(doc, pages, Settings(), client, [1])
    assert bool(doc.error) == bool(extra)
    assert bool(doc.fields["account_number"]) == (not extra)


def test_adapter_transport(db, monkeypatch):
    import io
    from vendorguard import semantic

    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_API_KEY", "unit-test-only")
    monkeypatch.setenv("LLM_MODEL", "test-model")

    def transport(request, timeout):
        payload = json.loads(request.data)
        assert payload["response_format"]["json_schema"]["strict"]
        assert payload["model"] == "test-model"
        assert "unit-test-only" not in str(payload)
        result = controlled(payload, timeout)
        result["usage"] = {"prompt_tokens": 123, "completion_tokens": 99}
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr(semantic, "urlopen", transport)
    assert submit().status == "APPROVED"
    assert snapshot(db)[-1]["tokens"]["prompt_tokens"] == 123
