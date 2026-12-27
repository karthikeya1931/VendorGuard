from datetime import date
import pytest
from vendorguard.validators import structure
from vendorguard.context import select_context
from vendorguard.semantic import CONTEXT, grounded, Claim
from tests.test_m1 import CASE, DOCS


@pytest.mark.parametrize(
    "expiry,issue,start,expected",
    [
        ("2028-01-01", "2022-04-01", "2022-04-01", "PASS"),
        ("2020-01-01", "2022-04-01", "2022-04-01", "FAIL"),
        ("2028-01-01", "2029-01-01", "2022-04-01", "FAIL"),
        ("2028-01-01", "2022-04-01", "2029-01-01", "FAIL"),
        (None, "2022-04-01", "2022-04-01", "PASS"),
        ("31/12/2028", "2022-04-01", "2022-04-01", "FAIL"),
        ("2028-02-31", "2022-04-01", "2022-04-01", "FAIL"),
        ("01/02/28", "2022-04-01", "2022-04-01", "FAIL"),
        ("2028-01-01", "invalid", "2022-04-01", "UNABLE_TO_VERIFY"),
    ],
)
def test_expiry(expiry, issue, start, expected):
    docs = [d["expected_extraction"].copy() for d in DOCS]
    docs[0].update(valid_to=expiry, issue_date=issue, valid_from=start)
    checks = structure(CASE["form_input"], docs, date(2026, 12, 27))
    assert next(r.result for r in checks if r.rule_id == "valid_to") == expected


def test_later_page_and_competitors():
    pages = [
        "Unrelated details\n" * 1000,
        "Account number: 001122334455\nRouting IFSC: TEST0123456",
        "Account number: 998877665544",
    ]
    selected = select_context(pages, ["account_number", "ifsc"], CONTEXT, 800)
    assert 2 in selected and 3 in selected
    assert "001122334455" in selected[2] and "998877665544" in selected[3]
    assert sum(map(len, selected.values())) <= 800
    grounded(
        Claim(
            field="ifsc", value="TEST0123456", quote="Routing IFSC: TEST0123456", page=2
        ),
        selected,
    )


def test_broad_fallback():
    selected = select_context(["x" * 1000, "y" * 1000], ["ifsc"], CONTEXT, 500)
    assert set(selected) == {1, 2} and sum(map(len, selected.values())) <= 500


def test_later_page_semantic_acceptance():
    import json
    from vendorguard.semantic import assist, Settings
    from vendorguard.parser import parse

    pages = [
        "Unrelated details\n" * 1000,
        "Account holder: North Ltd\nBank name: Example Bank\nBranch: Central\nAccount number: The account is 001122334455.\nIFSC: TEST0123456\nAccount type: Current",
    ]
    doc = parse(pages, "")

    def client(payload, timeout):
        request = json.loads(payload["messages"][1]["content"])
        assert "001122334455" in request["pages"]["2"]
        claim = dict(
            field="account_number",
            value="001122334455",
            quote="The account is 001122334455.",
            page=2,
        )
        return {"choices": [{"message": {"content": json.dumps({"claims": [claim]})}}]}

    assist(doc, pages, Settings(chars=500), client, [1])
    assert not doc.error and doc.pages["account_number"] == 2
