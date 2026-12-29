"""Offline development regressions. No independent-holdout claim or live calls."""

import io
import json
from pathlib import Path
from urllib.error import HTTPError
import pymupdf
import pytest

from vendorguard import router, execution
from vendorguard.document_ai import DocumentReply
from vendorguard.parser import parse, extract, TYPES
from vendorguard.semantic import Settings, request
from vendorguard.schemas import Document
from vendorguard.issues import derive
from vendorguard.validators import document_rule


def pdf(text):
    with pymupdf.open() as p:
        p.new_page().insert_text((25, 40), text, fontsize=9)
        return p.tobytes()


def reply(body):
    return {"choices": [{"message": {"content": json.dumps(body)}}]}


def never(*args, **kwargs):
    pytest.fail("No provider call permitted")


def test_all_pages_conflicting_pan_never_delegated(tmp_path):
    with pymupdf.open() as p:
        p.new_page().insert_text(
            (25, 40),
            "Name of Company: Independent Example Private Limited\nPAN: ABCDE1234F\nDate of Incorporation: 2020-01-01",
        )
        p.new_page().insert_text(
            (25, 40),
            "Office note: the Permanent Account Number of the above company is ABCDX4321G.",
        )
        doc = router.route(
            p.tobytes(), TYPES[1], tmp_path / "c.db", Settings(), never, [3]
        )
    assert doc.fields["pan"] is None and doc.failure_type == "CONFLICT"
    assert len({c["value"] for c in doc.candidates["pan"] if c["authoritative"]}) == 2
    issue = derive(
        "app", [document_rule(TYPES[1], doc)], {"documents": [{}, doc.model_dump(), {}]}
    )[0]
    assert issue.human_review_required and not issue.reupload_allowed


@pytest.mark.parametrize(
    "relative,field",
    [
        ("robustness_challenges/conflicting_pan.pdf", "pan"),
        ("vendors/V10/bank_verification.pdf", "account_number"),
    ],
)
def test_observed_development_conflicts(relative, field):
    root = Path("benchmarks/vendorguard_holdout_dataset")
    if not root.exists():
        pytest.skip("Optional user-supplied development corpus is absent")
    doc = extract((root / relative).read_bytes())
    assert doc.fields[field] is None
    assert doc.ambiguity[field] == "conflicting candidates"


def test_irrelevant_ids_and_identical_repeats_are_not_conflicts():
    text = "Name of Company: Independent Example Private Limited\nPAN: ABCDE1234F\nPAN: ABCDE1234F\nSupplier PAN: ZYXWV4321G\nDate of Incorporation: 2020-01-01"
    doc = parse([text], "")
    assert not doc.error and doc.fields["pan"] == "ABCDE1234F"
    assert any(
        not c["authoritative"] and c["value"] == "ZYXWV4321G"
        for c in doc.candidates["pan"]
    )
    bank = parse(
        [
            "Account Holder: Independent Example Ltd\nBank Name: Imaginary Bank\nBranch: Central\nAccount Number: 001122334455\nIFSC: TEST0000001\nAccount Type: Current\nMICR: 123456789\nCustomer ID: 998877665544\nPhone: 9000000001\nReference: 111122223333"
        ],
        "",
    )
    assert bank.fields["account_number"] == "001122334455" and not bank.error


@pytest.mark.parametrize("kind", ["GST", "PAN", "BANK", "OTHER", "AMBIGUOUS"])
def test_unknown_classification_fallback_uses_grounded_type_not_slot(tmp_path, kind):
    text = "Proof document\nIncome Tax Department\nGoods and Services Tax compliance evidence\nBank confirmation for settlement\nProcurement clause: Purchase order terms"
    quotes = {
        "GST": "Goods and Services Tax compliance evidence",
        "PAN": "Income Tax Department",
        "BANK": "Bank confirmation for settlement",
        "OTHER": "Purchase order terms",
        "AMBIGUOUS": "Proof document",
    }
    seen = []

    def model(payload, timeout):
        incoming = json.loads(payload["messages"][1]["content"])
        seen.append(incoming)
        assert "expected_upload_slot" not in incoming
        if (
            payload["response_format"]["json_schema"]["name"]
            != "document_classification"
        ):
            assert incoming["type"] in TYPES
            return reply(
                dict(
                    claims=[
                        dict(field=k, value=None, page=None, quote=None)
                        for k in incoming["fields"]
                    ]
                )
            )
        return reply(
            dict(
                detected_type=kind,
                evidence=[dict(page=1, quote=quotes[kind])],
            )
        )

    doc = router.route(
        pdf(text), TYPES[1], tmp_path / "unknown.db", Settings(), model, [3]
    )
    assert len(seen) >= 1 and doc.classification == kind
    if kind in {"GST", "BANK", "OTHER"}:
        assert doc.failure_type == "WRONG_TYPE"
    if kind == "AMBIGUOUS":
        assert doc.error and not doc.fields.get("document_type")


def test_document_level_response_cannot_invent_classification(tmp_path):
    def model(payload, timeout):
        return reply(
            dict(
                detected_type="BANK",
                evidence=[dict(page=1, quote="Invented bank statement")],
            )
        )

    doc = router.route(
        pdf("An unspecified internal proof document."),
        TYPES[2],
        tmp_path / "u.db",
        Settings(),
        model,
        [3],
    )
    assert doc.error and not doc.fields.get("document_type")


def test_partial_recovery_reuses_text_and_preserves_deterministic_facts(
    tmp_path, monkeypatch
):
    data = pdf(
        "Name of Company: Independent Example Private Limited\nPAN: ABCDE1234F\nThe company was incorporated on 5 August 2019."
    )
    available = [False]

    def model(payload, timeout):
        fields = json.loads(payload["messages"][1]["content"])["fields"]
        assert fields == ["date_of_incorporation"]
        return reply(
            dict(
                claims=[
                    dict(
                        field="date_of_incorporation",
                        value="5 August 2019",
                        page=1,
                        quote="The company was incorporated on 5 August 2019.",
                    )
                ]
                if available[0]
                else []
            )
        )

    first = router.route(data, TYPES[1], tmp_path / "p.db", Settings(), model, [3])
    assert not first.complete and first.fields["pan"] == "ABCDE1234F"
    available[0] = True
    monkeypatch.setattr(router, "extract", never)
    second = router.route(data, TYPES[1], tmp_path / "p.db", Settings(), model, [3])
    assert (
        second.partial_cache_hit
        and second.complete
        and second.fields["date_of_incorporation"] == "2019-08-05"
    )
    assert (
        second.fields["pan"] == first.fields["pan"]
        and second.raw_values["pan"] == first.raw_values["pan"]
    )
    third = router.route(
        data, TYPES[1], tmp_path / "p.db", Settings(max_wait=99), model, [3]
    )
    assert third.cache_hit and third.llm_calls == 0


@pytest.mark.parametrize(
    "text,category",
    [
        ("Rate limit on requests per minute", "RPM"),
        ("Token limit tokens per minute", "TPM"),
        ("Daily tokens per day quota exhausted", "DAILY_QUOTA"),
        ("Provider account restriction", "OTHER_PROVIDER_RESTRICTION"),
    ],
)
def test_rate_categories_sanitize_provider_body(text, category):
    exc = HTTPError(
        "https://synthetic.example",
        429,
        "",
        {"retry-after": "12"},
        io.BytesIO(
            json.dumps({"error": {"message": text + " SECRET-MUST-NOT-LOG"}}).encode()
        ),
    )
    info = execution.metadata(exc)
    assert info["category"] == category and info["retry_after_seconds"] == 12
    assert "SECRET" not in json.dumps(info)


def test_daily_quota_not_retried_and_long_retry_after_is_deferred():
    for body, headers, expected in [
        (
            {"error": {"message": "Daily tokens per day quota exhausted"}},
            {},
            "DAILY_QUOTA",
        ),
        ({"error": {"message": "tokens per minute"}}, {"retry-after": "120"}, "TPM"),
    ]:
        calls = []

        def model(payload, timeout):
            calls.append(1)
            raise HTTPError("", 429, "", headers, io.BytesIO(json.dumps(body).encode()))

        doc = Document(error="missing")
        request(doc, {"messages": []}, Settings(max_wait=1), model, [3])
        assert len(calls) == 1 and doc.retry_not_before > 0
        assert doc.api_attempts[0]["rate_limit"]["category"] == expected


def test_backoff_and_reset_header_scheduling():
    assert execution.duration("1m2.5s") == 62.5
    assert (
        execution.retry_delay(
            1, {}, Settings(backoff=0.5, max_wait=5), jitter=lambda a, b: 0
        )
        == 1
    )
    assert (
        execution.retry_delay(0, {"retry_after_seconds": 12}, Settings(max_wait=5))
        is None
    )
    assert execution.retry_delay(0, {"category": "DAILY_QUOTA"}, Settings()) is None


def test_deferred_partial_does_not_call_provider_again(tmp_path):
    data = pdf(
        "Name of Company: Independent Example Private Limited\nPAN: ABCDE1234F\nThe company was incorporated on 5 August 2019."
    )
    calls = []

    def model(payload, timeout):
        calls.append(1)
        raise HTTPError("", 429, "", {"retry-after": "120"}, None)

    first = router.route(
        data, TYPES[1], tmp_path / "d.db", Settings(max_wait=1), model, [3]
    )
    second = router.route(
        data, TYPES[1], tmp_path / "d.db", Settings(max_wait=1), model, [3]
    )
    assert (
        len(calls) == 1
        and first.failure_type == "TRANSIENT"
        and second.partial_cache_hit
    )
    assert not second.cache_hit and not second.complete


def test_safety_errors_never_go_to_semantic_classifier(tmp_path):
    doc = router.route(
        b"not a PDF", TYPES[0], tmp_path / "safe.db", Settings(enabled=True), never, [3]
    )
    assert doc.failure_type == "INVALID_FILE"


def test_structured_schema_rejects_unexpected_properties():
    with pytest.raises(ValueError):
        DocumentReply.model_validate(
            dict(
                detected_type="PAN",
                classification_page=None,
                classification_quote=None,
                claims=[],
                decision="APPROVED",
            )
        )


def test_configurable_token_cost_and_time_budget():
    budget = execution.Budget(3)
    assert not execution.reserve(budget, {"text": "large"}, Settings(total_tokens=1))
    assert budget[0] == 3
    assert not execution.reserve(budget, {}, Settings(max_cost=0))


def test_unknown_document_classifies_then_extracts_in_separate_grounded_requests(
    tmp_path,
):
    text = "Imaginary Bank\nAccount holder: Independent Example Private Limited\nBranch: Central\nOur settlement account 001122334455 is current.\nRouting identifier: TEST0000001"
    values = {
        "bank_name": ("Imaginary Bank", "Imaginary Bank"),
        "account_holder_name": (
            "Independent Example Private Limited",
            "Account holder: Independent Example Private Limited",
        ),
        "branch_name": ("Central", "Branch: Central"),
        "account_number": (
            "001122334455",
            "Our settlement account 001122334455 is current.",
        ),
        "account_type": ("current", "Our settlement account 001122334455 is current."),
        "ifsc": ("TEST0000001", "Routing identifier: TEST0000001"),
    }
    calls = []

    def model(payload, timeout):
        incoming = json.loads(payload["messages"][1]["content"])
        calls.append(1)
        if (
            payload["response_format"]["json_schema"]["name"]
            == "document_classification"
        ):
            return reply(
                dict(
                    detected_type="BANK",
                    evidence=[dict(page=1, quote="Imaginary Bank")],
                )
            )
        claims = [
            dict(field=k, value=values[k][0], page=1, quote=values[k][1])
            if k in values
            else dict(field=k, value=None, page=None, quote=None)
            for k in incoming["fields"]
        ]
        return reply(
            dict(
                claims=claims,
            )
        )

    doc = router.route(
        pdf(text), TYPES[2], tmp_path / "combined.db", Settings(), model, [3]
    )
    assert len(calls) == 2 and doc.complete and doc.classification == "BANK"
    assert doc.fields["account_number"] == "001122334455"
    assert doc.semantic_candidates and doc.deterministic_candidates


@pytest.mark.parametrize(
    "slot,extra",
    [
        (
            1,
            "Office note: Permanent Account Number of the above company is ABCDX4321G.",
        ),
        (2, "Office note: another account number is 112233445566."),
    ],
)
def test_conflicts_prevent_approval_in_otherwise_valid_workflow(
    tmp_path, monkeypatch, slot, extra
):
    from tests.test_m3 import CASES, files, TODAY, rows
    from vendorguard.workflow import run

    path = tmp_path / "approval.db"
    monkeypatch.setenv("DB_PATH", str(path))
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setenv("EMAIL_ENABLED", "false")
    pdfs = files(CASES["A1"])
    with pymupdf.open(stream=pdfs[slot], filetype="pdf") as p:
        p.new_page().insert_text((25, 40), extra)
        pdfs[slot] = p.tobytes()
    outcome = run(CASES["A1"]["form_input"], pdfs, today=TODAY, client=never)
    assert outcome.status == "PENDING"
    assert rows(path, "SELECT count(*) FROM vendor_master") == [(0,)]
    assert any(
        i.rule_code == TYPES[slot] and i.human_review_required for i in outcome.issues
    )


def test_daily_provider_cooldown_protects_next_document():
    calls = []

    def model(payload, timeout):
        calls.append(1)
        raise HTTPError(
            "",
            429,
            "",
            {},
            io.BytesIO(b'{"error":{"message":"daily tokens per day quota exhausted"}}'),
        )

    first, second = Document(error="missing"), Document(error="missing")
    request(first, {}, Settings(), model, [3])
    request(second, {}, Settings(), model, [3])
    assert len(calls) == 1 and second.llm_calls == 0 and second.retry_not_before > 0


def test_successful_response_reset_headers_prevent_next_rate_limit():
    info = execution.metadata(
        type(
            "Headers",
            (),
            {
                "headers": {
                    "X-RateLimit-Remaining-Tokens": "0",
                    "X-RateLimit-Reset-Tokens": "30s",
                }
            },
        )(),
        read_body=False,
    )
    calls = []

    def model(payload, timeout):
        calls.append(1)
        return {"choices": [], "_provider_rate_limit": info}

    request(Document(), {}, Settings(), model, [3])
    deferred = Document()
    request(deferred, {}, Settings(), model, [3])
    assert len(calls) == 1 and deferred.retry_not_before > 0
    assert info["category"] == "TPM"
