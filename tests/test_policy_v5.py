"""Revised policy controls: offline, no provider and no extraction answer injection."""

from datetime import date
import json
from pathlib import Path
import pytest
from vendorguard.validators import (
    gst_valid,
    gst_parts,
    gst_checksum,
    GST_JURISDICTIONS,
    normalize,
    structure,
    reconcile,
)
from vendorguard.issues import derive, summary
from tests.test_m1 import CASE, DOCS

TODAY = date(2026, 12, 28)


def make_gst(prefix="36", pan="AAACX1234A"):
    base = prefix + pan + "1Z"
    return next(
        base + c
        for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        if gst_checksum(base + c)
    )


def inputs():
    docs = [
        {k: normalize(k, v) for k, v in d["expected_extraction"].items()} for d in DOCS
    ]
    form = {k: normalize(k, v) for k, v in CASE["form_input"].items()}
    return form, docs


@pytest.mark.parametrize("code", list(GST_JURISDICTIONS))
def test_explicit_current_jurisdictions(code):
    assert gst_valid(make_gst(code))


@pytest.mark.parametrize("code", ["00", "25", "28", "39", "96", "98", "99", "AB"])
def test_unsupported_or_out_of_scope_jurisdictions(code):
    assert gst_parts(make_gst(code))["GSTIN_JURISDICTION"] is False
    assert not gst_valid(make_gst(code))


def test_checksum_shape_and_embedded_corporate_pan_are_distinct():
    good = make_gst("33")
    assert all(gst_parts(good).values())
    bad = good[:-1] + ("0" if good[-1] != "0" else "1")
    assert gst_parts(bad)["GSTIN_STRUCTURE"] and gst_parts(bad)["GSTIN_JURISDICTION"]
    assert gst_parts(bad)["GSTIN_CHECKSUM"] is False
    individual = make_gst("33", "AAAPX1234A")
    assert (
        gst_parts(individual)["GSTIN_STRUCTURE"]
        and gst_parts(individual)["GSTIN_CHECKSUM"]
    )
    assert gst_parts(individual)["GSTIN_EMBEDDED_PAN"] is False
    assert gst_parts("short")["GSTIN_STRUCTURE"] is False
    assert gst_parts("short")["GSTIN_CHECKSUM"] is None


@pytest.mark.parametrize(
    "category,eligible",
    [
        ("Current", True),
        ("Current Account", True),
        ("Cash Credit", False),
        ("CASH_CREDIT", False),
        ("Overdraft", False),
        ("Savings", False),
    ],
)
def test_account_eligibility_review_not_reupload(category, eligible):
    form, docs = inputs()
    form["account_type"] = normalize("account_type", category)
    checks = structure(form, docs, TODAY)
    check = next(r for r in checks if r.rule_id == "BANKING_ELIGIBILITY_REVIEW")
    assert (check.result == "PASS") == eligible
    issues = derive(
        "app", checks, {"form": form, "documents": [], "normalized_documents": docs}
    )
    relevant = [i for i in issues if i.rule_code == "BANKING_ELIGIBILITY_REVIEW"]
    if not eligible:
        assert (
            len(relevant) == 1
            and relevant[0].human_review_required
            and not relevant[0].reupload_allowed
        )
        assert form["account_type"] != "current"


@pytest.mark.parametrize(
    "category,eligible",
    [
        ("Regular", True),
        ("Casual Taxable Person", False),
        ("CASUAL_TAXABLE_PERSON", False),
        ("Composition", False),
    ],
)
def test_registration_eligibility(category, eligible):
    form, docs = inputs()
    docs[0]["registration_type"] = normalize("registration_type", category)
    checks = structure(form, docs, TODAY)
    check = next(r for r in checks if r.rule_id == "REGISTRATION_ELIGIBILITY_REVIEW")
    assert (check.result == "PASS") == eligible
    relevant = [
        i
        for i in derive("app", checks, {"form": form, "documents": []})
        if i.rule_code == "REGISTRATION_ELIGIBILITY_REVIEW"
    ]
    if not eligible:
        assert relevant[0].human_review_required and not relevant[0].reupload_allowed


@pytest.mark.parametrize(
    "issue,start,expiry,target,expected",
    [
        ("2022-03-01", "2022-04-01", "2028-01-01", "issue_date", "PASS"),
        ("2027-01-01", "2022-04-01", "2028-01-01", "issue_date", "FAIL"),
        ("2022-03-01", "2027-01-01", "2028-01-01", "valid_from", "FAIL"),
        ("2022-03-01", "2022-04-01", "2025-01-01", "valid_to", "FAIL"),
        ("2022-03-01", "2022-04-01", "2022-02-01", "valid_to", "FAIL"),
        ("2022-05-01", "2022-04-01", "2022-04-15", "valid_to", "FAIL"),
        ("invalid", "2022-04-01", "2028-01-01", "issue_date", "FAIL"),
        ("2022-03-01", "2022-04-01", None, "valid_to", "PASS"),
    ],
)
def test_date_combinations(issue, start, expiry, target, expected):
    form, docs = inputs()
    docs[0].update(issue_date=issue, valid_from=start, valid_to=expiry)
    checks = structure(form, docs, TODAY)
    assert next(r.result for r in checks if r.rule_id == target) == expected
    if target == "valid_to" and expected == "FAIL":
        assert any(
            i.reupload_allowed and i.affected_documents == ["gst_certificate"]
            for i in derive("app", checks, {"form": form, "documents": []})
        )
    if target == "valid_from":
        relevant = [
            i
            for i in derive("app", checks, {"form": form, "documents": []})
            if i.rule_code == "valid_from"
        ]
        assert relevant and not relevant[0].reupload_allowed


@pytest.mark.parametrize(
    "address",
    [
        "BLDG. 12, MAIN RD., Pune 411001",
        "Building 12\nMain Road, PUNE 411001",
        "Building 12 Main Road Pune 411001",
    ],
)
def test_harmless_address_formatting(address):
    assert normalize("registered_address", address) == normalize(
        "registered_address", "Building 12 Main Road Pune 411001"
    )


@pytest.mark.parametrize(
    "changed",
    [
        "Building 13 Main Road Pune 411001",
        "Building 12 Other Road Pune 411001",
        "Building 12 Main Road Mumbai 411001",
        "Building 12 Main Road Pune 411002",
    ],
)
def test_material_address_change_is_not_fuzzy_approved(changed):
    form, docs = inputs()
    form["registered_address"] = normalize(
        "registered_address", "Building 12 Main Road Pune 411001"
    )
    docs[0]["registered_address"] = normalize("registered_address", changed)
    assert (
        next(r.result for r in reconcile(form, docs) if r.rule_id == "ADDRESS")
        == "FAIL"
    )


def test_correspondence_address_is_not_registered_address_requirement():
    form, docs = inputs()
    form["correspondence_address"] = "Different correspondence locality and postal code"
    assert (
        next(r.result for r in reconcile(form, docs) if r.rule_id == "ADDRESS")
        == "PASS"
    )


def test_policy_oracle_is_separate_from_extraction(tmp_path, monkeypatch):
    root = Path("benchmarks/vendorguard_holdout_dataset")
    if not root.exists():
        pytest.skip("Optional development dataset unavailable")
    from evaluation.policy_only import evaluate
    from vendorguard import validators, parser, router, semantic

    def forbidden(*args, **kwargs):
        pytest.fail("No extraction/provider in policy-only evaluation")

    monkeypatch.setattr(parser, "extract", forbidden)
    monkeypatch.setattr(router, "route", forbidden)
    monkeypatch.setattr(semantic, "groq", forbidden)
    vendors = json.loads((root / "ground_truth.json").read_text())["vendors"]
    report = evaluate(vendors, tmp_path / "oracle.db", vars(validators), "decision-5.0")
    expected = json.loads(
        Path("benchmarks/policy_adjusted_expectations_decision_5_0.json").read_text()
    )["cases"]
    for actual, want in zip(report["results"], expected):
        assert actual["actual_policy_only"] == want["revised_expected"]
        assert set(want["required_issue_codes"]) <= {
            i["rule_code"] for i in actual["issues"]
        }
        if actual["vendor_id"] in {"V02", "V06"}:
            assert not actual["actions"]["documents"]
    assert report["approved_master_count"] == 5


def test_http400_diagnostic_has_code_not_provider_prose():
    import io
    from urllib.error import HTTPError
    from vendorguard.execution import metadata

    info = metadata(
        HTTPError(
            "",
            400,
            "",
            {},
            io.BytesIO(
                b'{"error":{"code":"json_validate_failed","type":"invalid_request_error","message":"Failed to generate JSON. SECRET PRIVATE BODY"}}'
            ),
        )
    )
    assert info["provider_error"]["cause"] == "STRUCTURED_OUTPUT_GENERATION_FAILED"
    assert "SECRET" not in json.dumps(info)


def test_issue_before_incorporation_still_fails():
    form, docs = inputs()
    docs[1]["date_of_incorporation"] = "2022-03-15"
    docs[0].update(issue_date="2022-03-01", valid_from="2022-04-01")
    assert (
        next(
            r.result for r in structure(form, docs, TODAY) if r.rule_id == "issue_date"
        )
        == "FAIL"
    )


@pytest.mark.parametrize("category", ["Cash Credit", "Overdraft"])
def test_actual_pdf_workflow_cannot_autoapprove_review_bank_categories(
    tmp_path, monkeypatch, category
):
    import pymupdf
    from tests.test_m3 import CASES, files, rows
    from vendorguard.workflow import run

    db = tmp_path / "bank.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setenv("EMAIL_ENABLED", "false")
    pdfs = files(CASES["A1"])
    with pymupdf.open(stream=pdfs[2], filetype="pdf") as p:
        for page in p:
            for rect in page.search_for("Current"):
                page.add_redact_annot(rect)
            page.apply_redactions()
        p.new_page().insert_text((25, 40), "Account Type: " + category)
        pdfs[2] = p.tobytes()
    result = run(
        dict(CASES["A1"]["form_input"], account_type=category), pdfs, today=TODAY
    )
    assert (
        result.status == "PENDING"
        and "BANKING_ELIGIBILITY_REVIEW" in result.reason_codes
    )
    assert not summary(result.issues)["documents"]
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(0,)]


@pytest.mark.parametrize("category", ["Casual Taxable Person", "Composition"])
def test_actual_pdf_workflow_registration_review_without_reupload(
    tmp_path, monkeypatch, category
):
    import pymupdf
    from tests.test_m3 import CASES, files, rows
    from vendorguard.workflow import run

    db = tmp_path / "reg.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setenv("EMAIL_ENABLED", "false")
    pdfs = files(CASES["A1"])
    source = DOCS[0]["expected_extraction"]
    labels = {
        "gstin": "GSTIN",
        "legal_name": "Legal Name",
        "trade_name": "Trade Name",
        "constitution_of_business": "Constitution of Business",
        "registered_address": "Registered Address",
        "valid_from": "Valid From",
        "issue_date": "Issue Date",
    }
    text = (
        "\n".join(
            label + ": " + source[key]
            for key, label in labels.items()
            if source.get(key)
        )
        + "\nRegistration Type: "
        + category
    )
    with pymupdf.open() as p:
        p.new_page().insert_text((25, 40), text, fontsize=9)
        pdfs[0] = p.tobytes()
    result = run(CASES["A1"]["form_input"], pdfs, today=TODAY)
    assert (
        result.status == "PENDING"
        and "REGISTRATION_ELIGIBILITY_REVIEW" in result.reason_codes
    )
    assert not summary(result.issues)["documents"]
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(0,)]
