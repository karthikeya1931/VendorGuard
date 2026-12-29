"""Exact source matching after defensible typography/whitespace normalization."""

import re
import unicodedata

TYPOGRAPHY = str.maketrans(
    {"‘": "'", "’": "'", "“": '"', "”": '"', "‐": "-", "‑": "-", "–": "-", "—": "-"}
)


def source_text(text):
    # NFC, not NFKC: do not fold full-width/confusable identifiers into ASCII.
    return " ".join(unicodedata.normalize("NFC", text).translate(TYPOGRAPHY).split())


def contains(quote, page):
    return (
        bool(quote.strip())
        and source_text(quote).casefold() in source_text(page).casefold()
    )


def value_in_quote(value, quote):
    return bool(
        re.search(
            r"(?<!\w)" + re.escape(source_text(value)) + r"(?!\w)", source_text(quote)
        )
    )


class EvidenceError(ValueError):
    """Static diagnostic code only; never source text or provider prose."""
