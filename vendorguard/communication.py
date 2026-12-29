"""Zero-token applicant messages. Never disclose another vendor's information."""

from .schemas import RuleResult


def compose(
    status: str,
    checks: list[RuleResult],
    app: str,
    version: int,
    vendor: str | None,
    actionable=None,
) -> tuple[str, str | None, list[str], list[str]]:
    issues = [r for r in checks if r.result not in {"PASS", "NOT_APPLICABLE"}]
    # An unperformed dependent lookup is not a prohibited-vendor accusation.
    if any(r.rule_id != "PROHIBITED_IDENTITY" for r in issues):
        issues = [
            r
            for r in issues
            if not (
                r.rule_id == "PROHIBITED_IDENTITY" and r.result == "UNABLE_TO_VERIFY"
            )
        ]
    codes = [r.rule_id for r in issues]
    ref = f"Application {app}, version {version}."
    if status == "APPROVED":
        return f"{ref} Offline checks passed. Vendor reference: {vendor}.", None, [], []
    if status == "REJECTED":
        return (
            f"{ref} REJECTED under a confirmed configured procurement eligibility policy. Ordinary resubmission is unavailable. Contact procurement for the recorded reason; this is not real-world sanctions screening.",
            None,
            codes,
            ["Contact procurement about the fictional policy exclusion."],
        )
    if actionable is None:
        from .issues import derive

        actionable = derive(app, checks, {})
    from .issues import summary

    plan = summary(actionable, status)
    opened = [i for i in actionable if i.resolution_status == "OPEN"]
    codes = list(dict.fromkeys(i.rule_code for i in opened))
    messages = list(
        dict.fromkeys(
            i.vendor_message for i in opened if i.resolution_owner == "VENDOR"
        )
    )
    labels = {
        "gst_certificate": "GST certificate",
        "pan_document": "company PAN document",
        "bank_verification": "bank verification document",
    }
    if plan["documents"]:
        messages.append(
            "Requested documents: "
            + ", ".join(labels.get(d, d) for d in plan["documents"])
            + "."
        )
    if plan["fields"]:
        messages.append(
            "Details to correct: "
            + ", ".join(f.replace("_", " ") for f in plan["fields"])
            + "."
        )
    if plan["human_review"]:
        messages.append(
            "Procurement is reviewing unresolved concerns. No replacement is requested for those review concerns unless explicitly listed above."
        )
    if "AWAITING_SYSTEM_RETRY" in plan["categories"]:
        messages.append(
            "Verification is temporarily incomplete due to a processing-service issue. Your existing information is retained."
        )
        if plan["retry_allowed"]:
            messages.append(
                "Use Retry Verification; do not upload the same documents again."
            )
        else:
            messages.append(
                "The service administrator must restore processing. No vendor reupload is requested for this technical issue."
            )
    if plan["documents"]:
        from .parser import TYPES

        retained = [name for name in TYPES if name not in plan["documents"]]
        messages.append(
            "Only the listed document replacements are needed. Other documents are retained: "
            + ", ".join(labels.get(d, d) for d in retained)
            + "."
        )
    if not any(i.resolution_owner == "VENDOR" for i in opened):
        messages.append(
            "No vendor correction is currently requested. Track this application for updates."
        )
    review = (
        "HIGH_RISK_MANUAL_REVIEW"
        if any(
            i.rule_code == "SHARED_BANK_ACCOUNT" and i.human_review_required
            for i in opened
        )
        else "INTERNAL_REVIEW"
        if plan["human_review"]
        else "VENDOR_CORRECTION"
        if messages and any(i.resolution_owner == "VENDOR" for i in opened)
        else None
    )
    return (
        ref
        + " Pending verification.\\n"
        + "\\n".join("- " + m for m in messages)
        + "\\nTrack this application using its reference and private resume token.",
        review,
        codes,
        messages,
    )
