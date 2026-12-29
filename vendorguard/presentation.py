"""Vendor-safe presentation; never changes a decision or its persisted evidence."""

from datetime import datetime
from .schemas import Issue
from .issues import summary


def clean(text):
    return str(text).replace("\\n", "\n")


def timestamp(value):
    try:
        return datetime.fromisoformat(value).strftime("%d %b %Y, %H:%M UTC")
    except (ValueError, TypeError):
        return "Time unavailable"


def status_view(status, issues=()):
    items = [i if isinstance(i, Issue) else Issue.model_validate(i) for i in issues]
    plan = summary(items, status)
    actions = list(
        dict.fromkeys(
            clean(i.vendor_message)
            for i in items
            if i.resolution_status == "OPEN" and i.resolution_owner == "VENDOR"
        )
    )
    if status == "APPROVED":
        title, message, action, color = (
            "Approved",
            "Your vendor registration has been successfully approved.",
            "No further action is required.",
            "success",
        )
    elif status == "REJECTED":
        title, message, action, color = (
            "Not approved",
            "Your application does not meet the configured procurement eligibility policy.",
            "Contact procurement for further information. Ordinary resubmission is unavailable.",
            "error",
        )
    elif actions:
        title, message, action, color = (
            "Action required",
            "Please correct the following information so we can continue.",
            "Replace only the requested documents or correct the indicated details. Other documents are retained.",
            "warning",
        )
    elif "AWAITING_SYSTEM_RETRY" in plan["categories"]:
        title, message, action, color = (
            "Processing delayed",
            "Processing could not be completed. Your information is saved.",
            "No document replacement is required. Please check back for an update.",
            "warning",
        )
    else:
        title, message, action, color = (
            "Under review",
            "Our procurement team is reviewing your application.",
            "No action is required at this time. We will notify you if additional information is needed.",
            "info",
        )
    return dict(
        title=title,
        message=message,
        action=action,
        color=color,
        actions=actions,
        human_review=plan["human_review"],
        documents=plan["documents"],
        fields=plan["fields"],
    )
