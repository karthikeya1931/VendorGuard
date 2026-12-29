"""Scoring safeguards; no holdout answers or parser tuning."""

from evaluation.holdout import compare_value, score_document, no_network
import pytest


def test_evaluator_normalization_preserves_identity_and_leading_zeros():
    assert compare_value("legal_name", "Example Pvt. Ltd.") == compare_value(
        "legal_name", "EXAMPLE PRIVATE LIMITED"
    )
    assert compare_value("account_number", "001234") != compare_value(
        "account_number", "1234"
    )
    assert compare_value("account_type", "CASH_CREDIT") == compare_value(
        "account_type", "cash credit"
    )
    assert compare_value("legal_name", "Example Alpha") != compare_value(
        "legal_name", "Example Beta"
    )


def test_null_on_unknown_document_does_not_count_as_present_success():
    expected = {
        "document_id": "independent",
        "document_type": "pan_document",
        "fields": {
            "pan": {"status": "present", "canonical_value": "ABCDE1234F"},
            "legal_name": {"status": "ambiguous", "canonical_value": None},
        },
    }
    empty = {
        k: {}
        for k in ("fields", "quotes", "pages", "raw_values", "ambiguity", "strategies")
    }
    scored = score_document(expected, empty)
    assert not scored[0]["correct"]
    assert scored[1]["correct"]
    empty["fields"]["legal_name"] = "One unsupported interpretation"
    assert not score_document(expected, empty)[1]["correct"]


def test_offline_network_guard():
    with pytest.raises(RuntimeError, match="disabled"):
        no_network("synthetic.example", 443)
