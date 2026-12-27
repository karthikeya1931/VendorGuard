"""Canonical document-first prefill and explicit provenance."""

from .parser import TYPES
from .validators import normalize, rule, MATCHES
from .schemas import RuleResult

COMPANY_TYPES = ("Private Limited Company",)
FIELDS = {
    "legal_name": (0, "legal_name"),
    "trade_name": (0, "trade_name"),
    "registered_address": (0, "registered_address"),
    "entity_type": (0, "constitution_of_business"),
    "gstin": (0, "gstin"),
    "date_of_incorporation": (1, "date_of_incorporation"),
    **{
        key: (2, key)
        for key in (
            "account_holder_name",
            "bank_name",
            "branch_name",
            "account_number",
            "ifsc",
            "account_type",
        )
    },
}


def prefill(documents: list[dict]) -> tuple[dict, dict]:
    values = {}
    origins = {}
    for key, (index, field) in FIELDS.items():
        if documents[index].get("fields", {}).get("document_type") != TYPES[index]:
            continue
        value = documents[index].get("fields", {}).get(field)
        if value:
            values[key] = value
            if (
                key == "entity_type"
                and normalize(key, value) == "private limited company"
            ):
                values[key] = "Private Limited Company"
            origins[key] = TYPES[index] + "." + field
    gst = values.get("gstin", "")
    if len(gst) == 15:
        values["pan"] = gst[2:12]
        origins["pan"] = "gst_certificate.gstin.embedded_pan"
    elif documents[1].get("fields", {}).get("document_type") == TYPES[1] and documents[
        1
    ].get("fields", {}).get("pan"):
        values["pan"] = documents[1]["fields"]["pan"]
        origins["pan"] = "pan_document.pan"
    return values, origins


def provenance(raw: dict, documents: list[dict]) -> tuple[dict, dict]:
    draft, origins = prefill(documents)
    corrections = {}
    for key, value in raw.items():
        if key not in draft:
            origins[key] = "vendor_declared"
        elif value != draft[key]:
            corrections[key] = {"document_prefill": draft[key], "vendor_value": value}
            origins[key] = "vendor_corrected"
    return origins, corrections


def source_basis(raw: dict, documents: list[dict]) -> dict:
    """Formatting-only edits still derive from the same original evidence."""
    draft, origins = prefill(documents)
    return {
        key: origin
        for key, origin in origins.items()
        if normalize(key, raw.get(key)) == normalize(key, draft[key])
    }


def adapt(checks: list[RuleResult], origins: dict) -> list[RuleResult]:
    result = []
    for check in checks:
        match = MATCHES.get(check.rule_id)
        same = False
        if match:
            index, field, form_key = match
            same = origins.get(form_key) == TYPES[index] + "." + field
        elif check.rule_id == "GSTIN_FORM_PAN":
            same = (
                origins.get("pan") == "gst_certificate.gstin.embedded_pan"
                and origins.get("gstin") == "gst_certificate.gstin"
            )
        if same and check.result == "PASS":
            check = check.model_copy(
                update={
                    "result": "NOT_APPLICABLE",
                    "basis": "same_document_source",
                    "explanation": "Vendor confirmed this document-sourced value. Same-source comparison is not independent corroboration.",
                }
            )
        result.append(check)
    return result


def cross_checks(docs: list[dict]) -> list[RuleResult]:
    results = []
    for code, index in (("CROSS_GST_PAN_NAME", 1), ("CROSS_GST_BANK_NAME", 2)):
        left = docs[0].get("legal_name")
        right = docs[index].get("legal_name" if index == 1 else "account_holder_name")
        results.append(
            rule(
                code,
                "Cross-document",
                left == right if left and right else None,
                "Independent GST legal name vs "
                + ("PAN legal name" if index == 1 else "bank holder"),
                "Match" if left and left == right else "Missing or differing names",
            )
        )
    return results
