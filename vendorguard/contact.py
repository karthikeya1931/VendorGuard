"""Portal-only contact policy, shared by live validation and final submission."""

import os
import re

EMAIL = re.compile(
    r"[^@\s.]+(?:\.[^@\s.]+)*@[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}", re.I
)


def mobile(value: str) -> str:
    if not value or not re.fullmatch(r"[+0-9 ()-]+", value.strip()):
        raise ValueError(
            "Enter an Indian mobile number: 10 digits, optionally prefixed with +91."
        )
    number = re.sub(r"[ ()-]", "", value.strip())
    for prefix in ("0091", "+91", "91"):
        if number.startswith(prefix) and len(number) - len(prefix) == 10:
            number = number[len(prefix) :]
            break
    starts = os.getenv("INDIAN_MOBILE_START_DIGITS", "6789")
    if not re.fullmatch(r"[0-9]{10}", number) or number[0] not in starts:
        raise ValueError(
            "Enter a 10-digit Indian mobile number beginning with an allowed digit (default 6–9)."
        )
    return "+91" + number


def validate(values: dict) -> tuple[dict, dict[str, str]]:
    clean = {
        k: str(values.get(k) or "").strip()
        for k in (
            "contact_person",
            "email",
            "phone_number",
            "product_category",
            "correspondence_address",
        )
    }
    errors = {}
    for key in ("contact_person", "product_category"):
        if not clean[key]:
            errors[key] = "This field is required."
    clean["email"] = clean["email"].lower()
    if not EMAIL.fullmatch(clean["email"]):
        errors["email"] = "Enter a business email such as contact@example.com."
    try:
        clean["phone_number"] = mobile(clean["phone_number"])
    except ValueError as exc:
        errors["phone_number"] = str(exc)
    for key, value in clean.items():
        if len(value) > 500:
            errors[key] = "Use at most 500 characters."
    return clean, errors
