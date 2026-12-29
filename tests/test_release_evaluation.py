import hashlib
import json
import pytest
from vendorguard.schemas import Document
from evaluation.release_evaluation import load_input_package, score_field


def package(tmp_path):
    vendors = []
    for i in range(5):
        docs = []
        for kind in ["gst_certificate", "pan_document", "bank_verification"]:
            name = f"{i}-{kind}.pdf"
            raw = b"%PDF-1.4 synthetic input contract test"
            (tmp_path / name).write_bytes(raw)
            docs.append(
                dict(
                    document_id=name,
                    document_type=kind,
                    path=name,
                    sha256=hashlib.sha256(raw).hexdigest(),
                )
            )
        vendors.append(
            dict(
                vendor_id=str(i),
                processing_order=i,
                contact=dict(contact_person="Synthetic"),
                documents=docs,
            )
        )
    data = dict(vendors=vendors)
    (tmp_path / "inputs.json").write_text(json.dumps(data))
    return data


def test_five_vendor_input_loader_does_not_read_ground_truth(tmp_path):
    package(tmp_path)
    (tmp_path / "ground_truth.json").write_text("NOT VALID JSON: must never be read")
    assert len(load_input_package(tmp_path)) == 5


@pytest.mark.parametrize("change", ["oracle", "escape", "fingerprint"])
def test_input_package_rejects_answers_and_unsafe_inputs(tmp_path, change):
    data = package(tmp_path)
    doc = data["vendors"][0]["documents"][0]
    if change == "oracle":
        doc["expected_extraction"] = {"pan": "SECRET_ORACLE"}
    elif change == "escape":
        doc["path"] = "../escape.pdf"
    else:
        doc["sha256"] = "0" * 64
    (tmp_path / "inputs.json").write_text(json.dumps(data))
    with pytest.raises(ValueError):
        load_input_package(tmp_path)


def test_raw_and_existing_policy_normalization_remain_distinct():
    result = score_field(
        "account_type",
        dict(status="present", printed_value="Current", canonical_value="Current"),
        Document(
            fields={"account_type": "current account"},
            raw_values={"account_type": "current account"},
        ),
    )
    assert result["canonical_match"] and not result["exact_raw_match"]


def test_invalid_identifiers_do_not_match_via_normalization_failure():
    result = score_field(
        "pan",
        dict(status="present", printed_value="BAD", canonical_value="BAD"),
        Document(fields={"pan": "BAD"}, raw_values={"pan": "BAD"}),
    )
    assert result["exact_raw_match"] and not result["canonical_match"]


def test_constitution_enum_encoding_is_not_literal_source_spelling():
    annotation = dict(
        status="present",
        printed_value="Private Limited Company",
        canonical_value="PRIVATE_LIMITED_COMPANY",
    )
    good = score_field(
        "constitution_of_business",
        annotation,
        Document(
            fields={"constitution_of_business": "Private Limited Company"},
            raw_values={"constitution_of_business": "Private Limited Company"},
        ),
    )
    bad = score_field(
        "constitution_of_business",
        annotation,
        Document(
            fields={"constitution_of_business": "Partnership"},
            raw_values={"constitution_of_business": "Partnership"},
        ),
    )
    assert good["exact_raw_match"] and good["canonical_match"]
    assert not bad["canonical_match"]
