import hashlib
import os
import re
from datetime import date
from threading import Lock
import pymupdf
from .schemas import Document

# PyMuPDF access is serialized across Streamlit sessions.
PDF_LOCK = Lock()
TYPES = ("gst_certificate", "pan_document", "bank_verification")
KEYS = {
    TYPES[
        0
    ]: "gstin legal_name trade_name constitution_of_business registered_address registration_type valid_from valid_to issue_date".split(),
    TYPES[1]: "pan legal_name date_of_incorporation".split(),
    TYPES[
        2
    ]: "account_holder_name bank_name branch_name account_number ifsc account_type micr pan certification_date".split(),
}
OPTIONAL = {"trade_name", "valid_to", "micr", "certification_date"}
LABELS = {key.replace("_", " "): key for keys in KEYS.values() for key in keys}
LABELS.update(
    {
        "principal place of business": "registered_address",
        "date of issue": "issue_date",
        "permanent account number (pan)": "pan",
        "permanent account number": "pan",
        "name of company": "legal_name",
        "company name": "legal_name",
        "account no.": "account_number",
        "ifsc code": "ifsc",
        "beneficiary name": "account_holder_name",
        "registration number (gstin)": "gstin",
        "trade name, if any": "trade_name",
        "address of principal place of business": "registered_address",
        "type of registration": "registration_type",
        "date of issue of certificate": "issue_date",
        "name / registered entity": "legal_name",
        "name of organization": "legal_name",
        "incorporated on": "date_of_incorporation",
        "beneficiary / payee": "account_holder_name",
        "name of account holder": "account_holder_name",
        "financial institution": "bank_name",
        "banking institution": "bank_name",
        "servicing branch": "branch_name",
        "branch / office": "branch_name",
        "beneficiary a/c no.": "account_number",
        "a/c number": "account_number",
        "electronic routing (ifsc)": "ifsc",
        "ifsc code for neft": "ifsc",
        "a/c category": "account_type",
        "nature of account": "account_type",
        "date": "certification_date",
    }
)
DATE_KEYS = {
    "valid_from",
    "valid_to",
    "issue_date",
    "date_of_incorporation",
    "certification_date",
}


def iso_date(value: str) -> str:
    """Indian day-first policy; no two-digit years or locale-dependent guesses."""
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return date.fromisoformat(value).isoformat()
    numeric = re.fullmatch(r"([0-9]{2})([./-])([0-9]{2})\2([0-9]{4})", value)
    if numeric:
        day, _, month, year = numeric.groups()
        return date(int(year), int(month), int(day)).isoformat()
    named = re.fullmatch(r"([0-9]{2})-([a-zA-Z]{3})-([0-9]{4})", value)
    if not named:
        raise ValueError("Unsupported date")
    day, abbr, year = named.groups()
    months = "jan feb mar apr may jun jul aug sep oct nov dec".split()
    return date(int(year), months.index(abbr.lower()) + 1, int(day)).isoformat()


def page_text(page: pymupdf.Page) -> str:
    blocks = page.get_text("blocks")
    lines = []
    consumed = set()
    for i, block in enumerate(blocks):
        if i in consumed or block[6] != 0:
            continue
        text = block[4].strip()
        if re.search(
            r"address of principal place of business$", " ".join(text.split()), re.I
        ):
            cells = [
                (j, b)
                for j, b in enumerate(blocks)
                if b[6] == 0 and b[0] > block[2] and abs(b[1] - block[1]) < 4
            ]
            if len(cells) == 1:
                j, cell = cells[0]
                consumed.add(j)
                text = re.sub(
                    r"place of\s+business", "Place of Business", text, flags=re.I
                )
                text += "\n" + " ".join(cell[4].split())
        lines.append(text)
    return "\n".join(lines)


def parse(pages: list[str], digest: str) -> Document:
    candidates: dict[str, dict[str, int]] = {}
    quotes = {}
    for number, text in enumerate(pages, 1):
        active = None
        source = ""
        validity = False
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if validity:
                validity = False
                period = re.fullmatch(r"From\s*:\s*(\S+)\s+To\s*:\s*(.+)", line, re.I)
                if period:
                    for key, value in zip(("valid_from", "valid_to"), period.groups()):
                        candidates.setdefault(key, {}).setdefault(value, number)
                        quotes.setdefault(key, line)
                    continue
            if line.casefold() == "period of validity":
                validity = True
                active = None
                continue
            if line.isdigit() and len(line) <= 2 and active == "registered_address":
                active = None
                continue
            if line.lower().startswith("permanent account number |"):
                continue
            parts = re.split(r"\s*[:|]\s*|\s{2,}", line, maxsplit=1)
            label = " ".join(parts[0].lower().split())
            if label in LABELS:
                active = LABELS[label]
                source = line
                candidates.setdefault(active, {})
                if len(parts) == 1 or not parts[1]:
                    continue
                line = parts[1]
            elif (
                active == "registered_address"
                and line.startswith("(")
                and len(candidates[active]) == 1
            ):
                prior = next(iter(candidates[active]))
                if candidates[active][prior] == number:
                    candidates[active].pop(prior)
                    line = prior + " " + line
            elif not active:
                continue
            candidates[active].setdefault(line, number)
            quotes.setdefault(
                active, source if source.endswith(line) else source + "\n" + line
            )
            if active != "registered_address":
                active = None
    types = [
        kind
        for kind, marker in zip(
            TYPES, ("gstin", "date_of_incorporation", "account_number")
        )
        if marker in candidates
    ]
    if len(types) != 1:
        return Document(digest=digest, error="Unknown or mixed document type")
    kind = types[0]
    fields = {"document_type": kind}
    evidence = {}
    raw = {}
    issues = []
    for key in KEYS[kind]:
        values = candidates.get(key, {})
        value = next(iter(values)) if len(values) == 1 else None
        if value:
            raw[key] = value
            evidence[key] = values[value]
        if key == "valid_to" and value and value.lower() in ("not applicable", "n/a"):
            value = None
        if value and key in DATE_KEYS:
            try:
                value = iso_date(value)
            except ValueError:
                issues.append(key)
                value = None
        optional = key in OPTIONAL or (key == "pan" and kind == TYPES[2])
        if len(values) > 1 or (not value and not optional):
            issues.append(key)
        fields[key] = value
    return Document(
        digest=digest,
        fields=fields,
        pages=evidence,
        raw_values=raw,
        quotes={k: quotes[k] for k in raw},
        method="deterministic",
        error="Missing or conflicting: " + ", ".join(issues) if issues else "",
    )


def extract(data: bytes) -> Document:
    if not data or len(data) > int(os.getenv("MAX_PDF_BYTES", "5242880")):
        return Document(error="Missing or oversized PDF")
    digest = hashlib.sha256(data).hexdigest()
    if not data.startswith(b"%PDF-"):
        return Document(digest=digest, error="Invalid PDF signature")
    try:
        with PDF_LOCK, pymupdf.open(stream=data, filetype="pdf") as pdf:
            if (
                pdf.needs_pass
                or pdf.is_repaired
                or not 1 <= len(pdf) <= int(os.getenv("MAX_PDF_PAGES", "5"))
            ):
                return Document(
                    digest=digest, error="Encrypted, damaged or unsupported page count"
                )
            pages = []
            for page in pdf:
                text = page_text(page)
                if not text.strip() or len(text) > 20000:
                    return Document(
                        digest=digest, error="Empty, scanned or excessive page text"
                    )
                pages.append(text)
    except (RuntimeError, ValueError, OverflowError, pymupdf.FileDataError):
        return Document(digest=digest, error="Unreadable PDF")
    return parse(pages, digest)
