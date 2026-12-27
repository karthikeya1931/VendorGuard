"""Authorized, evidence-scoped demo procurement actions. Never override identity."""

import hashlib
import json
import os
from uuid import uuid4
from .access import procurement
from .validators import rule
from .issues import latest, make
from .parser import TYPES

RESOLVABLE = {"SHARED_BANK_ACCOUNT", "PAN_MULTIPLE_GSTIN", "PROHIBITED_IDENTITY_REVIEW"}
POLICIES = {
    "FICTIONAL_INTERNAL_EXCLUSION": "Confirmed fictional internal procurement exclusion",
    "UNSUPPORTED_SCOPE": "Confirmed ineligibility under this demo's company scope",
}


def inspect(application_id, code):
    """Restricted evidence and master conflicts, never used by the public portal."""
    if not procurement(code):
        raise PermissionError("Procurement authorization required")
    from .portal import db_path
    from .database import connect, initialize
    from contextlib import closing

    path = db_path()
    initialize(path)
    with closing(connect(path)) as db:
        current = latest(db, application_id)
        f = current["snapshot"].get("normalized", {})
        current["master_conflicts"] = [
            dict(
                zip(
                    (
                        "vendor_id",
                        "legal_name",
                        "pan",
                        "gstin",
                        "account_number",
                        "ifsc",
                    ),
                    r,
                )
            )
            for r in db.execute(
                "SELECT v.vendor_id,v.legal_name,v.pan,v.gstin,v.account_number,v.ifsc "
                "FROM vendor_master v JOIN runs r ON r.run_id=v.run_id "
                "WHERE r.application_id<>? AND (v.gstin=? OR v.pan=? OR (v.account_number=? AND v.ifsc=?))",
                (
                    application_id,
                    f.get("gstin"),
                    f.get("pan"),
                    f.get("account_number"),
                    f.get("ifsc"),
                ),
            )
        ]
        current["communications"] = db.execute(
            "SELECT version,message,created_utc FROM notifications WHERE application_id=? ORDER BY rowid",
            (application_id,),
        ).fetchall()
        current["registry_relationships"] = [
            dict(zip(("legal_name", "pan", "gstin", "policy_reason"), r))
            for r in db.execute(
                "SELECT legal_name,pan,gstin,policy_reason FROM prohibited_vendors WHERE pan=? OR gstin=?",
                (f.get("pan"), f.get("gstin")),
            )
        ]
    return current


def scope(db, app, code, snapshot):
    f = snapshot["normalized"]
    peers = db.execute(
        """SELECT v.vendor_id,v.pan,v.gstin,v.account_number,v.ifsc
        FROM vendor_master v JOIN runs r ON r.run_id=v.run_id WHERE r.application_id<>?""",
        (app,),
    ).fetchall()
    if code == "PROHIBITED_IDENTITY_REVIEW":
        peers = db.execute(
            "SELECT legal_name,pan,gstin,policy_reason FROM prohibited_vendors WHERE pan=? OR gstin=? ORDER BY legal_name,pan,gstin",
            (f.get("pan"), f.get("gstin")),
        ).fetchall()
    elif code == "SHARED_BANK_ACCOUNT":
        peers = [r for r in peers if r[3:] == (f.get("account_number"), f.get("ifsc"))]
    else:
        peers = [r for r in peers if r[1] == f.get("pan")]
    content = [
        {k: f.get(k) for k in ("legal_name", "pan", "gstin", "account_number", "ifsc")},
        [d.get("digest") for d in snapshot["documents"]],
        sorted(peers),
    ]
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def validate(action, current):
    if not procurement(action.get("access_code", "")):
        raise PermissionError("Procurement authorization required")
    for name in ("actor", "reason"):
        if not str(action.get(name, "")).strip():
            raise ValueError("Reviewer identity and reason are required")
    if action.get("based_on_run") != current["run_id"]:
        raise ValueError("Application changed; reload before review")
    open_issues = {
        i.issue_id: i
        for i in current["issues"]
        if i.resolution_status == "OPEN"
        and (
            i.human_review_required
            or (
                action.get("action") == "system_retry"
                and i.resolution_owner in {"SYSTEM", "SYSTEM_ADMINISTRATOR"}
            )
        )
    }
    issue = open_issues.get(action.get("issue_id"))
    if not issue:
        raise ValueError("Select an unresolved human-review issue")
    kind = action.get("action")
    if kind not in {
        "request_correction",
        "resolve",
        "retain_pending",
        "reject",
        "system_retry",
    }:
        raise ValueError("Unsupported reviewer action")
    if kind in {"resolve", "reject"} and not action.get("evidence", "").strip():
        raise ValueError("Supporting evidence is required")
    if kind == "resolve" and issue.rule_code not in RESOLVABLE:
        raise ValueError(
            "This mandatory control cannot be overridden; request correction or investigation"
        )
    if (
        kind == "reject"
        and action.get("policy_code")
        not in set(
            os.getenv(
                "REVIEW_REJECTION_POLICIES",
                "FICTIONAL_INTERNAL_EXCLUSION,UNSUPPORTED_SCOPE",
            ).split(",")
        )
        & POLICIES.keys()
    ):
        raise ValueError("A configured blocking policy is required")
    if kind == "request_correction":
        if not action.get("instructions", "").strip():
            raise ValueError("Vendor-facing instructions are required")
        if action.get("document") not in TYPES and action.get("field") not in {
            "contact_person",
            "email",
            "phone_number",
            "product_category",
            "correspondence_address",
            "clarification",
        }:
            raise ValueError(
                "Identify a supported document or contact/clarification field"
            )
    return issue


def apply(db, app, checks, snapshot, current, action=None):
    """Return current controls, additional requests, and an action to audit."""
    all_actions = [
        json.loads(r[0])
        for r in db.execute(
            "SELECT details_json FROM review_actions WHERE application_id=? ORDER BY rowid",
            (app,),
        )
    ]
    recorded = None
    if action:
        issue = validate(action, current)
        recorded = {k: v for k, v in action.items() if k != "access_code"}
        recorded["rule_code"] = issue.rule_code
        recorded["scope"] = scope(db, app, issue.rule_code, snapshot)
        recorded["baseline_hashes"] = {
            d["expected"]: d.get("digest") for d in snapshot["documents"]
        }
        recorded["baseline_values"] = snapshot["form"]
        all_actions.append(recorded)
    decisions = {}
    for item in all_actions:
        decisions[item["issue_id"]] = item
    adjusted = []
    for check in checks:
        grant = next(
            (
                a
                for a in reversed(all_actions)
                if a["action"] == "resolve"
                and a["rule_code"] == check.rule_id
                and decisions.get(a["issue_id"]) is a
            ),
            None,
        )
        if (
            grant
            and check.rule_id in RESOLVABLE
            and grant["scope"] == scope(db, app, check.rule_id, snapshot)
            and check.result in {"FAIL", "WARNING"}
        ):
            check = check.model_copy(
                update={
                    "result": "PASS",
                    "basis": "reviewer_resolution",
                    "severity": "info",
                    "explanation": "This review flag was resolved under documented procurement evidence. Mandatory identity and document controls still apply.",
                    "required_action": "",
                }
            )
        adjusted.append(check)
    by_code = {r.rule_id: r for r in adjusted}
    requests = []
    waiting = set()
    for item in decisions.values():
        if item["action"] != "request_correction":
            continue
        document = item.get("document")
        field = item.get("field")
        underlying = by_code.get(item["rule_code"])
        passed = underlying is not None and underlying.result in {
            "PASS",
            "NOT_APPLICABLE",
        }
        answered = (
            field
            and bool(snapshot["form"].get(field))
            and snapshot["form"].get(field) != item["baseline_values"].get(field)
        )
        replaced = document and next(
            (
                d.get("digest")
                for d in snapshot["documents"]
                if d["expected"] == document
            ),
            None,
        ) != item["baseline_hashes"].get(document)
        readable = (
            document and by_code.get(document) and by_code[document].result == "PASS"
        )
        if (field == "clarification" and answered) or (
            passed and (answered or (replaced and readable))
        ):
            continue
        request = make(
            app,
            item["rule_code"],
            "VENDOR",
            "REPLACE_DOCUMENT"
            if document
            else "REQUEST_CLARIFICATION"
            if field == "clarification"
            else "EDIT_CONTACT_DETAILS",
            item["instructions"],
            [document] if document else [],
            [field] if field else [],
            suffix=item["action_id"],
        )
        requests.append(request)
        waiting.add(item["rule_code"])
    adjusted.append(
        rule(
            "REVIEWER_ACTIONS",
            "Review",
            not requests,
            "Complete the specific procurement correction request."
            if requests
            else "No outstanding reviewer-requested correction",
        )
    )
    rejected = next((a for a in reversed(all_actions) if a["action"] == "reject"), None)
    policy = rule(
        "REVIEWER_POLICY",
        "Review",
        not rejected,
        "Confirmed configured procurement policy exclusion."
        if rejected
        else "No reviewer-confirmed blocking policy",
    )
    if rejected:
        policy = policy.model_copy(
            update={
                "severity": "blocking",
                "required_action": "Contact procurement about the recorded policy reason.",
            }
        )
    adjusted.append(policy)
    return adjusted, requests, waiting, recorded


def execute(
    application_id: str,
    code: str,
    *,
    actor: str,
    action: str,
    issue_id: str,
    reason: str,
    based_on_run: str,
    evidence: str = "",
    document: str = "",
    field: str = "",
    instructions: str = "",
    policy_code: str = "",
    request_id: str | None = None,
    client=None,
):
    if not procurement(code):
        raise PermissionError("Procurement authorization required")
    from .portal import db_path
    from .database import connect, initialize
    from contextlib import closing

    path = db_path()
    initialize(path)
    with closing(connect(path)) as db:
        current = latest(db, application_id)
    details = dict(
        action_id=request_id or uuid4().hex,
        access_code=code,
        actor=actor,
        action=action,
        issue_id=issue_id,
        reason=reason,
        evidence=evidence,
        document=document,
        field=field,
        instructions=instructions,
        policy_code=policy_code,
        based_on_run=based_on_run,
    )
    from .workflow import run

    return run(
        None,
        [None] * 3,
        application_id=application_id,
        parent_version=current["version"],
        submission_id="review-" + details["action_id"],
        retry=True,
        review_action=details,
        client=client,
    )
