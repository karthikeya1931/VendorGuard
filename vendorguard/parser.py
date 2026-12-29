import json
from pathlib import Path
import hashlib
import os
import re
from datetime import date
from threading import Lock
import pymupdf
from pydantic import ConfigDict, create_model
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
SCHEMAS = {
    kind: create_model(
        kind,
        __config__=ConfigDict(strict=True, extra="forbid"),
        **{key: (str | None, ...) for key in keys},
    )
    for kind, keys in KEYS.items()
}
LABELS = {key.replace("_", " "): key for keys in KEYS.values() for key in keys}
ALIAS_FILE = Path(__file__).with_name("aliases.json")
LABELS.update(json.loads(ALIAS_FILE.read_text(encoding="utf8")))
if set(LABELS.values()) - set().union(*KEYS.values()):
    raise ValueError("Unknown canonical alias target")


def required(kind: str) -> set[str]:
    return set(KEYS[kind]) - OPTIONAL - ({"pan"} if kind == TYPES[2] else set())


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
        long = re.fullmatch(
            r"([0-9]{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+),?\s+([0-9]{4})", value, re.I
        )
        first = re.fullmatch(r"([A-Za-z]+)\s+([0-9]{1,2}),?\s+([0-9]{4})", value)
        if long or first:
            day, month, year = long.groups() if long else (first[2], first[1], first[3])
            names = "january february march april may june july august september october november december".split()
            matches = [
                i + 1 for i, m in enumerate(names) if month.casefold() in {m, m[:3]}
            ]
            if len(matches) == 1:
                return date(int(year), matches[0], int(day)).isoformat()
        raise ValueError("Unsupported date")
    day, abbr, year = named.groups()
    months = "jan feb mar apr may jun jul aug sep oct nov dec".split()
    return date(int(year), months.index(abbr.lower()) + 1, int(day)).isoformat()


def label_key(text: str) -> str | None:
    return LABELS.get(" ".join(text.casefold().strip(" :").split()))


def labelled(text):
    """Longest configured label prefix, independent of vendor/layout."""
    for label in sorted(LABELS, key=len, reverse=True):
        match = re.match(
            re.escape(label) + r"(?:\s*[:|=]\s*|\s+[-–]\s+|\s+)(.+)$", text, re.I
        )
        if match:
            return LABELS[label], match[1].strip(), label
    return None


def page_text(page: pymupdf.Page) -> str:
    """Read once. Reconstruct horizontal cells independently of drawing order."""
    text_page = page.get_textpage(flags=pymupdf.TEXTFLAGS_TEXT)
    blocks = text_page.extractBLOCKS()
    if sum(len(b[4]) for b in blocks) > 20000:
        raise ValueError("Text limit")
    cells = []
    geometry = {
        b["number"]: b["lines"]
        for b in text_page.extractDICT()["blocks"]
        if b["type"] == 0
    }
    for x, y, right, bottom, text, index, kind in blocks:
        if kind:
            continue
        parts = text.strip().splitlines()
        if not parts:
            continue
        # MuPDF can group an entire horizontal row as one block, even
        # when the cells were drawn right-to-left. Recover physical columns.
        spans = geometry.get(index, [])
        if len(spans) > 1 and all(abs(s["bbox"][1] - y) < 3 for s in spans):
            for s in spans:
                left, top, end, base = s["bbox"]
                value = "".join(v["text"] for v in s["spans"]).strip()
                if value:
                    cells.append((top, left, end, base, [value]))
            continue
        # Numbered rows may wrap the label in the left cell.
        if parts[0].isdigit() and len(parts) > 1:
            parts = parts[1:]
        joined = " ".join(parts)
        if label_key(joined):
            parts = [joined]
        cells.append((y, x, right, bottom, parts))
    rows = []
    for cell in sorted(cells):
        if not rows or cell[0] - rows[-1][0][0] > 3:
            rows.append([])
        rows[-1].append(cell)
    lines = []
    while rows:
        row = sorted(rows.pop(0), key=lambda c: c[1])
        # Table with a header row and aligned values below.
        if (
            len(row) > 1
            and rows
            and len(rows[0]) == len(row)
            and all(len(c[4]) == 1 and label_key(c[4][0]) for c in row)
        ):
            below = sorted(rows[0], key=lambda c: c[1])
            if all(
                abs(a[1] - b[1]) < 10 and b[0] - a[3] < 35 and not label_key(b[4][0])
                for a, b in zip(row, below)
            ):
                rows.pop(0)
                for a, b in zip(row, below):
                    lines.append(a[4][0].rstrip(" :") + " | " + " ".join(b[4]))
                continue
        for i, cell in enumerate(row):
            parts = cell[4]
            if (
                i
                and label_key(row[i - 1][4][-1])
                and not label_key(parts[0])
                and not any(label_key(s) for s in parts)
            ):
                lines[-1] = lines[-1].rstrip(" :") + " | " + " ".join(parts)
            else:
                lines.extend(parts)
    return "\n".join(lines)


PATTERNS = {
    "pan": r"[a-zA-Z]{5}[0-9]{4}[a-zA-Z]",
    "gstin": r"[A-Za-z0-9]{15}",
    "ifsc": r"[a-zA-Z]{4}0[A-Za-z0-9]{6}",
    "account_number": r"[0-9]+",
}


def canonical(key: str, value: str) -> str | None:
    if not any(c.isalnum() for c in value) or re.search(
        r"for software testing only|not an issued document", value, re.I
    ):
        raise ValueError("Unreliable field context")
    if key == "valid_to" and value.casefold() in {"not applicable", "n/a"}:
        return None
    if key in DATE_KEYS:
        return iso_date(value)
    if key in PATTERNS and not re.fullmatch(PATTERNS[key], value):
        raise ValueError("Invalid identifier")
    if not value.strip() or len(value) > 500:
        raise ValueError("Invalid field")
    return value


def parse(pages: list[str], digest: str) -> Document:
    candidates = {}

    def add(key: str, value: str, page: int, quote: str, strategy: str) -> None:
        candidates.setdefault(key, []).append((value, page, quote, strategy))

    for number, text in enumerate(pages, 1):
        lines = [s.strip() for s in text.splitlines() if s.strip()]
        for i, line in enumerate(lines):
            if line.casefold() == "period of validity" and i + 1 < len(lines):
                period = re.fullmatch(
                    r"From\s*:\s*(\S+)\s+To\s*:\s*(.+)", lines[i + 1], re.I
                )
                if period:
                    for key, value in zip(("valid_from", "valid_to"), period.groups()):
                        add(key, value, number, lines[i + 1], "validity-range")
                continue
            parts = re.split(r"\s*[:|=]\s*|\s{2,}|\s+[-–]\s+", line, maxsplit=1)
            key = label_key(parts[0])
            prefix = labelled(line) if not key else None
            if prefix:
                key, value, label = prefix
                parts = [label, value]
            if not key:
                continue
            if (
                key == "pan"
                and parts[0].casefold() == "permanent account number"
                and "|" in line
                and len(parts) > 1
                and not re.fullmatch(PATTERNS[key], parts[1])
            ):
                continue
            candidates.setdefault(key, [])
            if len(parts) > 1 and parts[1]:
                value = parts[1]
                if key in {"registered_address", "legal_name", "account_holder_name"}:
                    for extra in lines[i + 1 : i + 6]:
                        if (
                            extra.isdigit()
                            or label_key(extra)
                            or labelled(extra)
                            or re.search(
                                r"synthetic|testing only|reference|acknowledg|jurisdiction|certificate reflects",
                                extra,
                                re.I,
                            )
                        ):
                            break
                        if key != "registered_address" and re.search(
                            r"\b(?:limited|ltd\.?|company)\s*$", value, re.I
                        ):
                            break
                        value += " " + extra
                add(
                    key,
                    value,
                    number,
                    line.replace(" | ", "\n")
                    + (
                        "\n" + value[len(parts[1]) :].strip()
                        if value != parts[1]
                        else ""
                    ),
                    "table" if "|" in line else "inline",
                )
            elif i + 1 < len(lines):
                value = lines[i + 1]
                if label_key(re.split(r"[:|=]", value)[0]):
                    continue
                if key in {"registered_address", "legal_name", "account_holder_name"}:
                    for extra in lines[i + 2 : i + 6]:
                        if (
                            extra.isdigit()
                            or label_key(extra.split(":")[0])
                            or labelled(extra)
                            or ":" in extra
                            or extra.casefold()
                            in {"date of liability", "period of validity"}
                        ):
                            break
                        if key != "registered_address" and re.search(
                            r"\b(?:limited|ltd\.?|company)\s*$", value, re.I
                        ):
                            break
                        if (
                            key != "registered_address"
                            or value.endswith(",")
                            or extra.startswith("(")
                        ):
                            value += " " + extra
                        else:
                            break
                add(key, value, number, line + "\n" + value, "adjacent")

    content = " ".join(" ".join(pages).lower().split())
    # Bank names often appear as a letterhead, not a labelled field.
    if "bank_name" not in candidates and ("account" in content and "ifsc" in content):
        for number, text in enumerate(pages, 1):
            for line in text.splitlines():
                if re.fullmatch(
                    r"[A-Za-z][A-Za-z &.'-]{3,90}\bBank", line.strip(), re.I
                ):
                    add("bank_name", line.strip(), number, line.strip(), "heading")
    signals = [
        "gstin" in candidates or "gst registration" in content,
        "date_of_incorporation" in candidates or "corporate tax identity" in content,
        "account_number" in candidates
        or ("ifsc" in content and re.search(r"\baccount\b", content)),
    ]
    kinds = [k for k, signal in zip(TYPES, signals) if signal]
    if "bank_verification" in kinds and re.search(r"bank|ifsc", content):
        kinds = (
            ["bank_verification"]
            if not re.search(
                r"certificate of registration|gst registration certificate", content
            )
            else kinds
        )
    if (
        not kinds
        and re.search(r"\bpan\b|permanent account number", content)
        and re.search(r"incorporat|formation|income tax|company", content)
    ):
        kinds = ["pan_document"]
    from .evidence import enforce

    if len(kinds) != 1:
        classification = (
            "OTHER"
            if not kinds
            and re.search(
                r"(?im)^(?:purchase order|invoice|delivery note)\b", "\n".join(pages)
            )
            else "AMBIGUOUS"
        )
        return enforce(
            Document(
                digest=digest,
                classification=classification,
                error="Unknown or mixed document type",
                deterministic_candidates={
                    k: [
                        dict(value=e[0], page=e[1], quote=e[2], strategy=e[3])
                        for e in v
                    ]
                    for k, v in candidates.items()
                },
            ),
            pages,
        )
    kind = kinds[0]
    doc = Document(
        digest=digest,
        fields={"document_type": kind},
        method="deterministic",
        classification=dict(zip(TYPES, ("GST", "PAN", "BANK")))[kind],
        deterministic_candidates={
            k: [dict(value=e[0], page=e[1], quote=e[2], strategy=e[3]) for e in v]
            for k, v in candidates.items()
        },
    )
    from .evidence import TYPE_SIGNALS

    for number, text in enumerate(pages, 1):
        line = next(
            (
                s
                for s in text.splitlines()
                if re.search(TYPE_SIGNALS[doc.classification], s, re.I)
            ),
            None,
        )
        if line:
            doc.classification_evidence.append(
                dict(
                    source="deterministic",
                    detected_type=doc.classification,
                    page=number,
                    quote=line,
                )
            )
            break
    for key in KEYS[kind]:
        entries = candidates.get(key, [])
        doc.candidate_counts[key] = len(entries)
        doc.fields[key] = None
        if not entries:
            if key in required(kind):
                doc.ambiguity[key] = "missing"
            continue
        if (
            len(entries) == 1
            and key in PATTERNS
            and not re.fullmatch(PATTERNS[key], entries[0][0])
        ):
            # A sentence under a label needs semantic association, not a
            # first-regex-match decision. Retain malformed bare IDs as failures.
            if " " in entries[0][0] and re.search(
                r"(?<!\w)" + PATTERNS[key] + r"(?!\w)", entries[0][0]
            ):
                doc.ambiguity[key] = "ambiguous context"
                continue
        if key in required(kind):
            absent = [
                e[0].strip().casefold()
                in {"not provided", "not supplied", "not available", "not stated"}
                for e in entries
            ]
            if any(absent):
                doc.ambiguity[key] = (
                    "explicitly absent" if all(absent) else "conflicting candidates"
                )
                continue
        try:
            values = [canonical(key, e[0]) for e in entries]
        except ValueError as exc:
            doc.ambiguity[key] = (
                "ambiguous context"
                if str(exc) == "Unreliable field context"
                else "invalid source value"
            )
            continue
        if len({" ".join((v or "").casefold().split()) for v in values}) > 1:
            doc.ambiguity[key] = "conflicting candidates"
            continue
        doc.fields[key] = values[0]
        doc.raw_values[key], doc.pages[key], doc.quotes[key], doc.strategies[key] = (
            entries[0]
        )
    if doc.ambiguity:
        doc.error = "; ".join(f"{k}: {v}" for k, v in doc.ambiguity.items())
    return enforce(doc, pages)


def extract(data: bytes, *, source: list[str] | None = None) -> Document:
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
    if source is not None:
        source.extend(pages)
    return parse(pages, digest)
