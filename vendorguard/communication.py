"""Zero-token applicant messages. Never disclose another vendor's information."""

from .schemas import RuleResult


def compose(
    status: str, checks: list[RuleResult], app: str, version: int, vendor: str | None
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
            f"{ref} Rejected under the fictional internal prohibited-vendor policy. Contact procurement; this is not real-world sanctions screening.",
            None,
            codes,
            ["Contact procurement about the fictional policy exclusion."],
        )
    risk = any(r.severity == "high-risk" for r in issues)
    if risk:
        review = (
            "HIGH_RISK_MANUAL_REVIEW"
            if "SHARED_BANK_ACCOUNT" in codes
            else "INTERNAL_REVIEW"
        )
        return (
            f"{ref} Internal review is required before approval. Procurement will review the registration or bank details. No payment eligibility has been confirmed.",
            review,
            codes,
            [
                "Procurement must review the flagged controls; no automatic override is available."
            ],
        )
    actions = []
    if {"PAN_DOCUMENT_MISMATCH", "GSTIN_PAN_DOCUMENT_MISMATCH"} & set(codes):
        actions.append(
            "Provide a corrected corporate PAN document consistent with your GSTIN and application."
        )
    actions.extend(
        dict.fromkeys(
            r.required_action
            for r in issues
            if r.required_action
            and r.rule_id
            not in {"PAN_DOCUMENT_MISMATCH", "GSTIN_PAN_DOCUMENT_MISMATCH"}
        )
    )
    return (
        ref
        + " Corrections required:\n"
        + "\n".join("- " + a for a in actions)
        + "\nResubmit corrections under the same application ID; retain unchanged documents.",
        "VENDOR_CORRECTION",
        codes,
        actions,
    )
