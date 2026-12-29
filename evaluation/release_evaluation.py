"""Offline release-evaluation contracts; no network or production changes."""

import hashlib
import json
from pathlib import Path
from vendorguard.parser import TYPES, canonical
from vendorguard.validators import normalize

CONTACT = {
    "contact_person",
    "email",
    "phone_number",
    "product_category",
    "correspondence_address",
}


def load_input_package(
    root: Path, expected_vendors=5, expected_pdfs=15, input_file=None
):
    """Read only input metadata, never ground_truth.json. Reject oracle keys."""
    root = root.resolve()
    data = json.loads((input_file or root / "inputs.json").read_text(encoding="utf-8"))
    if set(data) != {"vendors"} or len(data["vendors"]) != expected_vendors:
        raise ValueError("Input package vendor count/schema mismatch")
    records = []
    ids = set()
    doc_ids = set()
    orders = set()
    for vendor in data["vendors"]:
        if set(vendor) != {"vendor_id", "processing_order", "contact", "documents"}:
            raise ValueError("Only vendor input metadata is permitted")
        if vendor["vendor_id"] in ids or vendor["processing_order"] in orders:
            raise ValueError("Duplicate vendor/order")
        ids.add(vendor["vendor_id"])
        orders.add(vendor["processing_order"])
        if set(vendor["contact"]) - CONTACT:
            raise ValueError("Unsupported contact metadata")
        documents = {}
        for doc in vendor["documents"]:
            if set(doc) != {"document_id", "document_type", "path", "sha256"}:
                raise ValueError("Only document input metadata is permitted")
            path = (root / doc["path"]).resolve()
            if not path.is_relative_to(root) or doc["document_id"] in doc_ids:
                raise ValueError("Unsafe path or duplicate document ID")
            doc_ids.add(doc["document_id"])
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != doc["sha256"] or not raw.startswith(
                b"%PDF-"
            ):
                raise ValueError("PDF signature/fingerprint mismatch")
            kind = doc["document_type"]
            if kind not in TYPES or kind in documents:
                raise ValueError("Invalid upload slots")
            documents[kind] = raw
        if set(documents) != set(TYPES):
            raise ValueError("Three upload slots required")
        records.append(
            dict(
                vendor_id=vendor["vendor_id"],
                processing_order=vendor["processing_order"],
                contact=vendor["contact"],
                pdfs=[documents[k] for k in TYPES],
            )
        )
    if len(doc_ids) != expected_pdfs:
        raise ValueError("Document count mismatch")
    return sorted(records, key=lambda r: r["processing_order"])


def score_field(field, annotation, document):
    """Post-extraction only. Raw equality never conflated with business aliases."""
    actual = document.fields.get(field)
    raw = document.raw_values.get(field)
    printed = annotation.get("printed_value")
    target = annotation.get("canonical_value")

    def normalized(value):
        if value is None:
            return None
        try:
            value = canonical(field, str(value))
        except ValueError:
            return object()
        # Dataset enum encoding is not literal source spelling. Decode only
        # categorical schema tokens; use the preexisting entity normalizer.
        if field == "constitution_of_business":
            return normalize("entity_type", value.replace("_", " "))
        return normalize(field, value)

    return dict(
        exact_raw_match=raw == printed,
        canonical_match=normalized(actual) == normalized(target),
        actual_raw=raw,
        actual=actual,
        expected_printed=printed,
        expected_canonical=target,
        status=annotation["status"],
    )


def freeze(root: Path, destination: Path):
    """Hash non-secret runtime and policy/data files; never inspect env contents."""
    paths = list((root / "vendorguard").glob("*.py")) + [
        root / "vendorguard/aliases.json",
        root / "vendorguard/gst_jurisdictions.json",
        root / "benchmarks/policy_adjusted_expectations_decision_5_0.json",
    ]
    for folder in [
        "tests/fixtures/vendorguard_test_dataset",
        "benchmarks/vendorguard_holdout_dataset",
    ]:
        paths.extend(
            p
            for p in (root / folder).rglob("*")
            if p.is_file() and p.suffix in {".pdf", ".json", ".csv"}
        )
    result = {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in paths
    }
    destination.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
