from datetime import date
import re
import os
from rapidfuzz.fuzz import ratio
from .schemas import Form, RuleResult, Document
from .parser import TYPES

PAN = r"[A-Z]{3}C[A-Z][0-9]{4}[A-Z]"
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
REQUIRED = set(Form.model_fields) - {
    "phone_number",
    "trade_name",
    "correspondence_address",
    "clarification",
}
FORMATS = {
    "email": r"[^@\s.]+(?:\.[^@\s.]+)*@[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}",
    "phone_number": r"\+?[0-9]{7,15}",
    "pan": PAN,
    "ifsc": r"[A-Z]{4}0[A-Z0-9]{6}",
    "account_number": r"[0-9]{%d,%d}"
    % (int(os.getenv("ACCOUNT_MIN", "8")), int(os.getenv("ACCOUNT_MAX", "18"))),
    "entity_type": "private limited company",
    "account_type": "current",
}
MATCHES = {
    "GSTIN_DOCUMENT_MISMATCH": (0, "gstin", "gstin"),
    "GST_NAME": (0, "legal_name", "legal_name"),
    "TRADE": (0, "trade_name", "trade_name"),
    "ENTITY": (0, "constitution_of_business", "entity_type"),
    "ADDRESS": (0, "registered_address", "registered_address"),
    "PAN_DOCUMENT_MISMATCH": (1, "pan", "pan"),
    "PAN_NAME": (1, "legal_name", "legal_name"),
    "INCORPORATION": (1, "date_of_incorporation", "date_of_incorporation"),
    "BANK_HOLDER": (2, "account_holder_name", "legal_name"),
    **{
        key.upper() + "_MATCH": (2, key, key)
        for key in (
            "account_holder_name",
            "account_number",
            "bank_name",
            "branch_name",
            "ifsc",
            "account_type",
        )
    },
}
DATES = (
    (1, "date_of_incorporation"),
    (0, "valid_from"),
    (0, "issue_date"),
    (0, "valid_to"),
    (2, "certification_date"),
)
MANDATORY = (
    {
        "FORM",
        "GSTIN",
        "REGISTRATION",
        "GSTIN_FORM_PAN",
        "GSTIN_PAN_DOCUMENT_MISMATCH",
        "BANK_PAN",
        "MASTER",
        "DUPLICATE_GSTIN",
        "PAN_MULTIPLE_GSTIN",
        "SHARED_BANK_ACCOUNT",
        "APPROVED_IDENTITY_CHANGE",
        "PROHIBITED_IDENTITY",
        "CROSS_GST_PAN_NAME",
        "CROSS_GST_BANK_NAME",
        "VENDOR_CONFIRMATION",
        "REVIEWER_ACTIONS",
        "PROHIBITED_IDENTITY_REVIEW",
        "REVIEWER_POLICY",
    }
    | set(FORMATS)
    | set(MATCHES)
    | set(TYPES)
    | {key for _, key in DATES}
)


def normalize(key: str, value: str | None) -> str:
    value = " ".join((value or "").split())
    if key in {"pan", "gstin", "ifsc"}:
        return value.upper()
    if key in {"legal_name", "account_holder_name", "entity_type"}:
        words = re.findall(r"\w+", value.casefold())
        normalized = " ".join(
            {"pvt": "private", "ltd": "limited"}.get(w, w) for w in words
        )
        if key == "entity_type" and normalized in {
            "private limited",
            "private limited company",
        }:
            return "private limited company"
        return normalized
    return value.casefold()


def gst_valid(value: str) -> bool:
    if not re.fullmatch("36" + PAN + r"[1-9A-Z]Z[A-Z0-9]", value):
        return False
    total = 0
    for i, char in enumerate(value[:-1]):
        total += sum(divmod(ALPHABET.index(char) * (1 + i % 2), 36))
    return ALPHABET[-total % 36] == value[-1]


def rule(
    code: str,
    stage: str,
    ok: bool | None,
    reason: str,
    evidence: str = "",
    risk: bool = False,
) -> RuleResult:
    return RuleResult(
        rule_id=code,
        stage=stage,
        result="PASS" if ok else "FAIL" if ok is False else "UNABLE_TO_VERIFY",
        severity="info" if ok else "high-risk" if risk else "correctable",
        evidence=evidence,
        explanation=reason,
        required_action=""
        if ok
        else "Internal review"
        if risk
        else "Check and resubmit: " + reason,
    )


def intake(form: dict[str, str]) -> RuleResult:
    missing = sorted(k for k in REQUIRED if not form[k])
    return rule(
        "FORM",
        "Intake",
        not missing,
        "Missing: " + ", ".join(missing) if missing else "Required fields present",
    )


def structure(
    f: dict[str, str], docs: list[dict[str, str]], today: date
) -> list[RuleResult]:
    checks = []
    for key, pattern in FORMATS.items():
        value = f[key]
        ok = (
            bool(re.fullmatch(pattern, value))
            if value
            else True
            if key == "phone_number"
            else None
        )
        checks.append(
            rule(
                key,
                "Format",
                ok,
                f"{key}: {pattern}"
                if value or key != "phone_number"
                else "Optional phone omitted",
            )
        )
    checks.append(
        rule(
            "GSTIN",
            "Format",
            gst_valid(f["gstin"]) if f["gstin"] else None,
            "GSTIN structure, state 36 and checksum",
        )
    )
    reg = docs[0].get("registration_type")
    checks.append(
        rule(
            "REGISTRATION",
            "Format",
            reg == "regular" if reg else None,
            "Regular GST registration",
        )
    )
    dates = {}
    invalid = set()
    for index, key in DATES:
        value = docs[index].get(key)
        if value:
            try:
                parsed = date.fromisoformat(value)
                if parsed.isoformat() != value:
                    raise ValueError("Noncanonical date")
                dates[key] = parsed
            except ValueError:
                invalid.add(key)
    for index, key in DATES:
        value = docs[index].get(key)
        ok = None
        if key in invalid:
            ok = False
        elif key in dates:
            parsed = dates[key]
            ok = parsed >= today if key == "valid_to" else parsed <= today
            dependencies = {
                "valid_from": ["date_of_incorporation"],
                "issue_date": ["date_of_incorporation", "valid_from"],
                "valid_to": ["issue_date", "valid_from"],
            }.get(key, [])
            for dependency in dependencies:
                if dependency not in dates:
                    ok = False if ok is False else None
                elif parsed < dates[dependency]:
                    ok = False
        elif key in ("valid_to", "certification_date"):
            ok = True
        checks.append(
            rule(
                key,
                "Dates",
                ok,
                key + " (ISO date and chronology)",
                value or "Not supplied",
            )
        )
    return checks


def reconcile(f: dict[str, str], docs: list[dict[str, str]]) -> list[RuleResult]:
    checks = []
    for code, (index, key, source) in MATCHES.items():
        a, b = f[source], docs[index].get(key, "")
        ok = a == b if a and b else None
        if code == "TRADE" and not a and not b:
            ok = True
        evidence = " vs ".join(
            ("****" + v[-4:] if len(v) > 4 else "****")
            if key == "account_number"
            else v or "—"
            for v in (a, b)
        )
        if source == "legal_name" and a and b and not ok:
            evidence += f" (similarity {ratio(a, b):.0f}%, advisory)"
        checks.append(
            rule(
                code, "Compare", ok, f"Form {source} vs {TYPES[index]} {key}", evidence
            )
        )
    for code, pan in [
        ("GSTIN_FORM_PAN", f["pan"]),
        ("GSTIN_PAN_DOCUMENT_MISMATCH", docs[1].get("pan")),
    ]:
        ids = [f["gstin"], docs[0].get("gstin", "")]
        ok = (
            all(g[2:12] == pan for g in ids)
            if pan and all(len(g) == 15 for g in ids)
            else None
        )
        checks.append(
            rule(
                code,
                "Compare",
                ok,
                "Embedded PAN in both GSTINs vs "
                + ("form" if code == "GSTIN_FORM_PAN" else "PAN document"),
            )
        )
    bank_pan = docs[2].get("pan")
    checks.append(
        rule(
            "BANK_PAN",
            "Compare",
            not bank_pan or bank_pan == f["pan"],
            "Bank PAN if supplied",
        )
    )
    return checks


def document_rule(kind: str, doc: Document) -> RuleResult:
    actual = doc.fields.get("document_type")
    return rule(
        kind,
        "PDF",
        not doc.error and actual == kind,
        doc.error or f"Expected {kind}, detected {actual}",
        doc.method,
    )


def decide(checks: list[RuleResult]) -> str:
    complete = {r.rule_id for r in checks} == MANDATORY and len(checks) == len(
        MANDATORY
    )
    if any(
        r.rule_id in {"PROHIBITED_IDENTITY", "REVIEWER_POLICY"}
        and r.severity == "blocking"
        and r.result == "FAIL"
        for r in checks
    ):
        return "REJECTED"
    return (
        "APPROVED"
        if complete
        and all(
            r.result == "PASS"
            or (r.rule_id == "PAN_MULTIPLE_GSTIN" and r.result == "NOT_APPLICABLE")
            or (
                r.rule_id in set(MATCHES) | {"GSTIN_FORM_PAN"}
                and r.result == "NOT_APPLICABLE"
                and r.basis == "same_document_source"
            )
            for r in checks
        )
        else "PENDING"
    )
