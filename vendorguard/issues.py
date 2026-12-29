"""Deterministic rule-to-action policy. No vendor names or model decisions."""

import hashlib
import json
from .schemas import Issue, RuleResult
from .parser import TYPES
from .validators import normalize, gst_valid

CONTACT_FIELDS = {
    "contact_person",
    "email",
    "phone_number",
    "product_category",
    "correspondence_address",
    "clarification",
}
DOC_FIELDS = {
    TYPES[0]: {
        "legal_name",
        "trade_name",
        "registered_address",
        "entity_type",
        "gstin",
        "pan",
    },
    TYPES[1]: {"date_of_incorporation"},
    TYPES[2]: {
        "account_holder_name",
        "bank_name",
        "branch_name",
        "account_number",
        "ifsc",
        "account_type",
    },
}
HUMAN_CODES = {
    "DUPLICATE_GSTIN",
    "PAN_MULTIPLE_GSTIN",
    "SHARED_BANK_ACCOUNT",
    "APPROVED_IDENTITY_CHANGE",
    "GST_NAME",
    "PAN_NAME",
    "BANK_HOLDER",
    "CROSS_GST_PAN_NAME",
    "CROSS_GST_BANK_NAME",
    "GSTIN_FORM_PAN",
    "GSTIN_DOCUMENT_MISMATCH",
    "PAN_DOCUMENT_MISMATCH",
    "GSTIN_PAN_DOCUMENT_MISMATCH",
    "ACCOUNT_HOLDER_NAME_MATCH",
    "ACCOUNT_NUMBER_MATCH",
    "IFSC_MATCH",
    "BANK_NAME_MATCH",
    "BRANCH_NAME_MATCH",
}
TAX_CODES = {"PAN_DOCUMENT_MISMATCH", "GSTIN_PAN_DOCUMENT_MISMATCH"}


def make(app, code, owner, action, message, docs=(), fields=(), suffix=""):
    identity = hashlib.sha256(
        json.dumps(
            [app, code, list(docs), list(fields), suffix], sort_keys=True
        ).encode()
    ).hexdigest()
    return Issue(
        issue_id=identity,
        rule_code=code,
        resolution_owner=owner,
        action_type=action,
        affected_documents=list(docs),
        affected_fields=list(fields),
        reupload_allowed=owner == "VENDOR"
        and action in {"UPLOAD_MISSING_DOCUMENT", "REPLACE_DOCUMENT"},
        retry_allowed=owner == "SYSTEM" and action == "RETRY_PROCESSING",
        human_review_required=owner == "PROCUREMENT_REVIEWER",
        vendor_message=message,
        severity="HIGH" if owner == "PROCUREMENT_REVIEWER" else "MEDIUM",
    )


def tax_anchor(snapshot):
    """Configured offline policy: valid GST registration is the tax anchor.
    This is a source-priority policy, not majority voting or issued-ID verification.
    Disable with TAX_ANCHOR=review to route unresolved source contradictions to people.
    """
    import os

    if os.getenv("TAX_ANCHOR", "gst").lower() != "gst":
        return False
    f = {k: normalize(k, v) for k, v in snapshot.get("form", {}).items()}
    docs = snapshot.get("normalized_documents", [])
    if len(docs) != 3:
        return False
    gst, pan, _ = docs
    value = gst.get("gstin", "")
    return bool(
        gst_valid(value)
        and f.get("gstin") == value
        and f.get("pan") == value[2:12]
        and gst.get("legal_name")
        and gst.get("legal_name") == pan.get("legal_name") == f.get("legal_name")
    )


def derive(app: str, checks: list[RuleResult], snapshot: dict) -> list[Issue]:
    result = []
    docs = snapshot.get("documents", [])
    if len(docs) < 3 and checks == []:
        return [
            make(
                app,
                kind,
                "VENDOR",
                "UPLOAD_MISSING_DOCUMENT",
                "Original evidence is unavailable; upload this document for current verification.",
                [kind],
            )
            for kind in TYPES
        ]
    failed_docs = {
        r.rule_id
        for r in checks
        if r.rule_id in TYPES and r.result not in {"PASS", "NOT_APPLICABLE"}
    }
    for r in checks:
        if r.result in {"PASS", "NOT_APPLICABLE"}:
            continue
        code = r.rule_id
        failed_codes = {
            c.rule_id for c in checks if c.result not in {"PASS", "NOT_APPLICABLE"}
        }
        if code == "GSTIN" and failed_codes & {
            "GSTIN_STRUCTURE",
            "GSTIN_JURISDICTION",
            "GSTIN_CHECKSUM",
            "GSTIN_EMBEDDED_PAN",
        }:
            continue
        if (
            code == "account_type" and "BANKING_ELIGIBILITY_REVIEW" in failed_codes
        ) or (
            code == "REGISTRATION" and "REGISTRATION_ELIGIBILITY_REVIEW" in failed_codes
        ):
            continue
        if code == "MASTER" or code in {"REVIEWER_ACTIONS"}:
            continue
        if code == "PROHIBITED_IDENTITY" and r.result == "UNABLE_TO_VERIFY":
            continue
        if (
            code in {"PROHIBITED_IDENTITY", "REVIEWER_POLICY"}
            and r.severity == "blocking"
        ):
            result.append(
                make(
                    app,
                    code,
                    "NONE",
                    "CONTACT_PROCUREMENT",
                    "This application is closed under a configured fictional procurement policy. Contact procurement for information.",
                )
            )
            continue
        if code in TYPES:
            d = docs[TYPES.index(code)] if len(docs) > TYPES.index(code) else {}
            failure = d.get("failure_type", "")
            error = d.get("error", "").lower()
            if not failure:
                if (
                    "unavailable" in error
                    or "credentials" in error
                    or "http 401" in error
                ):
                    failure = "CONFIGURATION"
                elif (
                    "timeout" in error
                    or "http 429" in error
                    or any("http " + c in error for c in ("500", "502", "503", "504"))
                ):
                    failure = "TRANSIENT"
                elif any(
                    word in error
                    for word in (
                        "unreadable",
                        "encrypted",
                        "oversized",
                        "scanned",
                        "signature",
                        "page count",
                        "missing or oversized",
                        "prior pdf unavailable",
                    )
                ):
                    failure = "INVALID_FILE"
                else:
                    failure = "UNCERTAIN"
            if failure in {
                "MISSING",
                "INVALID_FILE",
                "WRONG_TYPE",
                "SCANNED",
                "LIMIT",
                "MISSING_INFORMATION",
            }:
                action = (
                    "UPLOAD_MISSING_DOCUMENT"
                    if failure == "MISSING"
                    else "REPLACE_DOCUMENT"
                )
                message = {
                    "MISSING": "Upload the missing required document.",
                    "WRONG_TYPE": "Replace this upload with the correct document type.",
                    "SCANNED": "Upload a text-readable PDF; scanned/image-only documents are unsupported.",
                    "LIMIT": "Upload a PDF within the supported byte and page limits.",
                    "MISSING_INFORMATION": "Provide a complete document containing the explicitly missing required information.",
                }.get(failure, "Upload an accessible, readable PDF without a password.")
                result.append(
                    make(
                        app,
                        code,
                        "VENDOR",
                        action,
                        message,
                        [code],
                        list(d.get("ambiguity", {})),
                    )
                )
            elif failure == "TRANSIENT":
                result.append(
                    make(
                        app,
                        code,
                        "SYSTEM",
                        "RETRY_PROCESSING",
                        "The document-processing service is temporarily unavailable. Your information is retained; retry verification.",
                        [code],
                    )
                )
            elif failure == "CONFIGURATION":
                result.append(
                    make(
                        app,
                        code,
                        "SYSTEM_ADMINISTRATOR",
                        "CONTACT_PROCUREMENT",
                        "Verification is temporarily unavailable. The service administrator must restore processing; do not reupload the same document.",
                        [code],
                    )
                )
            else:
                result.append(
                    make(
                        app,
                        code,
                        "PROCUREMENT_REVIEWER",
                        "AWAIT_HUMAN_REVIEW",
                        "Procurement must inspect the existing readable document evidence. No replacement is requested yet.",
                        [code],
                        list(d.get("ambiguity", {})),
                    )
                )
            result[-1].internal_message = d.get("error", "Unresolved extraction")[:500]
            continue
        if code in {"email", "phone_number"} or (
            code == "FORM"
            and any(
                not snapshot.get("form", {}).get(k)
                for k in ("email", "contact_person", "product_category")
            )
        ):
            fields = (
                [code]
                if code != "FORM"
                else [
                    k
                    for k in ("email", "contact_person", "product_category")
                    if not snapshot.get("form", {}).get(k)
                ]
            )
            result.append(
                make(
                    app,
                    code,
                    "VENDOR",
                    "EDIT_CONTACT_DETAILS",
                    "Correct or complete your contact information. No document reupload is needed.",
                    fields=fields,
                )
            )
            continue
        if code == "FORM" and failed_docs:
            continue
        # Unknown dependent checks do not blame the vendor for extraction failures.
        if failed_docs and r.result == "UNABLE_TO_VERIFY":
            continue
        if code in TAX_CODES and tax_anchor(snapshot):
            result.append(
                make(
                    app,
                    code,
                    "VENDOR",
                    "REPLACE_DOCUMENT",
                    "Provide a corrected corporate PAN document consistent with your GSTIN and application.",
                    [TYPES[1]],
                    ["pan"],
                )
            )
        elif code in {"BANKING_ELIGIBILITY_REVIEW", "REGISTRATION_ELIGIBILITY_REVIEW"}:
            result.append(
                make(
                    app,
                    code,
                    "PROCUREMENT_REVIEWER",
                    "AWAIT_HUMAN_REVIEW",
                    (
                        "Banking eligibility review"
                        if code == "BANKING_ELIGIBILITY_REVIEW"
                        else "Registration eligibility review"
                    )
                    + " is required for the documented category. No document replacement is requested.",
                )
            )
        elif code == "valid_to" and r.result == "FAIL":
            result.append(
                make(
                    app,
                    code,
                    "VENDOR",
                    "REPLACE_DOCUMENT",
                    "Provide a current GST registration document with valid expiry dates.",
                    [TYPES[0]],
                    ["valid_to"],
                )
            )
        elif code == "valid_from" and "not yet effective" in r.explanation:
            result.append(
                make(
                    app,
                    code,
                    "PROCUREMENT_REVIEWER",
                    "AWAIT_HUMAN_REVIEW",
                    r.explanation
                    + ". Verification must remain pending; no replacement is requested solely for future effectiveness.",
                )
            )
        elif code == "entity_type":
            result.append(
                make(
                    app,
                    code,
                    "VENDOR",
                    "CONTACT_PROCUREMENT",
                    "This demo supports private limited companies only. Contact procurement about scope eligibility.",
                )
            )
        elif code in HUMAN_CODES or r.severity == "high-risk":
            message = (
                "Your banking information requires internal review. No document replacement is requested."
                if code == "SHARED_BANK_ACCOUNT"
                else "Procurement is reviewing the identity or registration relationship. No replacement is requested yet."
            )
            result.append(
                make(app, code, "PROCUREMENT_REVIEWER", "AWAIT_HUMAN_REVIEW", message)
            )
        elif r.result == "UNABLE_TO_VERIFY" and failed_docs:
            continue
        else:
            result.append(
                make(
                    app,
                    code,
                    "PROCUREMENT_REVIEWER",
                    "AWAIT_HUMAN_REVIEW",
                    "Procurement must clarify this verification discrepancy before approval. No reupload is requested yet.",
                )
            )
        result[-1].internal_message = r.explanation
    return result


def summary(issues: list[Issue], status="PENDING") -> dict:
    opened = [i for i in issues if i.resolution_status == "OPEN"]
    if status != "PENDING":
        return {
            "categories": [],
            "documents": [],
            "fields": [],
            "retry_allowed": False,
            "human_review": False,
        }
    categories = set()
    for i in opened:
        if i.resolution_owner == "VENDOR":
            categories.add(
                "AWAITING_VENDOR_DOCUMENTS"
                if i.reupload_allowed
                else "AWAITING_VENDOR_DETAILS"
            )
        elif i.resolution_owner == "PROCUREMENT_REVIEWER":
            categories.add("AWAITING_HUMAN_REVIEW")
        elif i.resolution_owner in {"SYSTEM", "SYSTEM_ADMINISTRATOR"}:
            categories.add("AWAITING_SYSTEM_RETRY")
    return {
        "categories": sorted(categories),
        "documents": sorted(
            {d for i in opened if i.reupload_allowed for d in i.affected_documents}
        ),
        "fields": sorted(
            {
                f
                for i in opened
                if i.resolution_owner == "VENDOR"
                for f in i.affected_fields
                if f in CONTACT_FIELDS
            }
        ),
        "retry_allowed": any(i.retry_allowed for i in opened),
        "human_review": any(i.human_review_required for i in opened),
    }


def latest(db, app):
    row = db.execute(
        "SELECT run_id,version,status,snapshot,rules,technical_status FROM runs WHERE application_id=? ORDER BY rowid DESC LIMIT 1",
        (app,),
    ).fetchone()
    if not row:
        raise ValueError("Application not found")
    stored = db.execute(
        "SELECT issue_json FROM run_issues WHERE run_id=?", (row[0],)
    ).fetchall()
    snapshot = json.loads(row[3])
    checks = [RuleResult.model_validate(r) for r in json.loads(row[4])]
    issues = (
        [Issue.model_validate_json(i[0]) for i in stored]
        if stored
        else derive(app, checks, snapshot)
    )
    return {
        "run_id": row[0],
        "version": row[1],
        "status": row[2],
        "snapshot": snapshot,
        "rules": checks,
        "issues": issues,
        "technical_status": row[5],
    }


def enforce(current, raw, actual, inherited, retry=False):
    if current["status"] != "PENDING":
        raise ValueError(
            "Application is closed; ordinary correction and retry are unavailable."
        )
    plan = summary(current["issues"])
    if retry:
        if not plan["retry_allowed"]:
            raise ValueError("No vendor-initiated system retry is permitted.")
        if raw != current["snapshot"]["form"] or actual != inherited:
            raise ValueError("A retry cannot change submitted information.")
        return
    if not plan["documents"] and not plan["fields"]:
        raise ValueError("No vendor correction is currently requested.")
    allowed = set(plan["fields"])
    for kind in plan["documents"]:
        allowed |= DOC_FIELDS[kind]
    old = current["snapshot"]["form"]
    for key in CONTACT_FIELDS:
        if not old.get(key):
            allowed.add(key)
    for key in set(raw) | set(old):
        if (raw.get(key) or "") != (old.get(key) or "") and key not in allowed:
            raise ValueError("This field is not currently open for correction: " + key)
    for i, kind in enumerate(TYPES):
        if actual[i] != inherited[i] and kind not in plan["documents"]:
            raise ValueError("Replacement is not currently permitted for " + kind)


def persist(db, app, run, issues, previous):
    previous_by_id = {i.issue_id: i for i in previous}
    current_by_id = {i.issue_id: i for i in issues}
    for identity, old in previous_by_id.items():
        if identity not in current_by_id:
            current_by_id[identity] = old.model_copy(
                update={"resolution_status": "RESOLVED"}
            )
    from .database import now
    from uuid import uuid4

    for item in current_by_id.values():
        db.execute(
            "INSERT INTO run_issues VALUES(?,?,?)",
            (run, item.issue_id, item.model_dump_json()),
        )
        before = previous_by_id.get(item.issue_id)
        event = (
            "OPENED"
            if before is None
            else "REVALIDATED"
            if before.resolution_status == item.resolution_status
            else item.resolution_status
        )
        db.execute(
            "INSERT INTO issue_events VALUES(?,?,?,?,?,?,?)",
            (
                uuid4().hex,
                app,
                item.issue_id,
                run,
                event,
                item.model_dump_json(),
                now(),
            ),
        )
