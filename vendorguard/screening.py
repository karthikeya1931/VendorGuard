"""State-dependent controls. Invoke only inside the final write transaction."""

from .schemas import RuleResult
from .validators import rule, normalize


def screen(db, f: dict, app: str, checks: list[RuleResult]) -> list[RuleResult]:
    peers = db.execute(
        """SELECT v.legal_name,v.pan,v.gstin,v.account_number,v.ifsc
        FROM vendor_master v JOIN runs r ON r.run_id=v.run_id
        WHERE r.application_id<>?""",
        (app,),
    ).fetchall()
    duplicate = any(row[2] == f["gstin"] for row in peers) if f["gstin"] else None
    pan_related = (
        any(row[1] == f["pan"] and row[2] != f["gstin"] for row in peers)
        if f["pan"] and f["gstin"]
        else None
    )
    shared = (
        any(
            row[3] == f["account_number"]
            and row[4] == f["ifsc"]
            and (
                row[1] != f["pan"]
                or row[2] != f["gstin"]
                or normalize("legal_name", row[0]) != f["legal_name"]
            )
            for row in peers
        )
        if all(f[k] for k in ("pan", "gstin", "legal_name", "account_number", "ifsc"))
        else None
    )
    existing = db.execute(
        """SELECT v.vendor_id,v.pan,v.gstin FROM vendor_master v
        JOIN runs r ON r.run_id=v.run_id WHERE r.application_id=?""",
        (app,),
    ).fetchone()
    changed = bool(existing and (existing[1] != f["pan"] or existing[2] != f["gstin"]))
    results = [
        rule(
            "DUPLICATE_GSTIN",
            "Screen",
            not duplicate if duplicate is not None else None,
            "This GSTIN already has an approved registration; contact procurement."
            if duplicate
            else "No separate approved registration with the same GSTIN",
            risk=bool(duplicate),
        ),
        rule(
            "SHARED_BANK_ACCOUNT",
            "Screen",
            not shared if shared is not None else None,
            "Bank details require internal review before approval."
            if shared
            else "No shared banking conflict",
            risk=bool(shared),
        ),
        rule(
            "APPROVED_IDENTITY_CHANGE",
            "Screen",
            not changed,
            "Approved tax identity cannot be replaced without internal review."
            if changed
            else "Approved application identity unchanged",
            risk=changed,
        ),
        rule(
            "MASTER", "Screen", True, "State-dependent controls evaluated individually"
        ),
    ]
    if pan_related:
        results.append(
            RuleResult(
                rule_id="PAN_MULTIPLE_GSTIN",
                stage="Screen",
                result="WARNING",
                severity="high-risk",
                evidence="",
                explanation="Same PAN across GST registrations may be legitimate; relationship requires review.",
                required_action="Procurement must verify the relationship between registrations.",
            )
        )
    elif pan_related is None:
        results.append(
            rule(
                "PAN_MULTIPLE_GSTIN",
                "Screen",
                None,
                "PAN and GSTIN required for registration relationship check",
            )
        )
    else:
        results.append(
            RuleResult(
                rule_id="PAN_MULTIPLE_GSTIN",
                stage="Screen",
                result="NOT_APPLICABLE",
                severity="info",
                evidence="",
                explanation="No other GST registration with this PAN; relationship review is not applicable.",
                required_action="",
            )
        )
    identity_rules = {
        "pan",
        "GSTIN",
        "gst_certificate",
        "pan_document",
        "PAN_DOCUMENT_MISMATCH",
        "GSTIN_DOCUMENT_MISMATCH",
        "GSTIN_FORM_PAN",
        "GSTIN_PAN_DOCUMENT_MISMATCH",
        "GST_NAME",
        "PAN_NAME",
    }
    identity = {
        r.rule_id
        for r in checks
        if r.result == "PASS"
        or (r.result == "NOT_APPLICABLE" and r.basis == "same_document_source")
    }
    identity_rules |= {"CROSS_GST_PAN_NAME"}
    verified = identity_rules <= identity
    match = (
        db.execute(
            "SELECT 1 FROM prohibited_vendors WHERE legal_name=? AND pan=? AND gstin=?",
            (f["legal_name"], f["pan"], f["gstin"]),
        ).fetchone()
        if verified
        else None
    )
    prohibited = rule(
        "PROHIBITED_IDENTITY",
        "Policy",
        not match if verified else None,
        "Exact verified identity matches the fictional internal prohibited-vendor policy."
        if match
        else "No fictional internal policy match"
        if verified
        else "Identity evidence is insufficient for policy screening",
    )
    if match:
        prohibited = prohibited.model_copy(
            update={
                "severity": "blocking",
                "required_action": "Contact procurement about this fictional internal policy exclusion.",
            }
        )
    results.append(prohibited)
    # A partial tax-identity relationship is investigation, never automatic rejection.
    related = bool(
        verified
        and not match
        and db.execute(
            "SELECT 1 FROM prohibited_vendors WHERE pan=? OR gstin=? LIMIT 1",
            (f["pan"], f["gstin"]),
        ).fetchone()
    )
    results.append(
        rule(
            "PROHIBITED_IDENTITY_REVIEW",
            "Policy",
            not related,
            "A partial fictional internal registry relationship requires identity investigation."
            if related
            else "No unresolved partial fictional registry relationship",
            risk=related,
        )
    )
    return results
