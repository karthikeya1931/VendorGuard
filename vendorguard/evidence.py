"""Document-wide role-aware candidate checks, independent of extraction/model."""

import re
from .source_matching import contains, source_text

IDENTIFIERS = {
    "pan": r"(?<![A-Za-z0-9])[A-Za-z]{5}[0-9]{4}[A-Za-z](?![A-Za-z0-9])",
    "gstin": r"(?<![A-Za-z0-9])[0-9]{2}[A-Za-z]{5}[0-9]{4}[A-Za-z][1-9A-Za-z]Z[A-Za-z0-9](?![A-Za-z0-9])",
    "ifsc": r"(?<![A-Za-z0-9])[A-Za-z]{4}0[A-Za-z0-9]{6}(?![A-Za-z0-9])",
    "account_number": r"(?<![A-Za-z0-9])[0-9]{8,18}(?![A-Za-z0-9])",
}
ROLE = {
    "pan": r"\bpan\b|permanent\s+account\s+number|corporate\s+tax\s+(?:identity|identifier)",
    "gstin": r"\bgstin\b|gst\s+(?:registration|identification)|registration\s+(?:number|no)",
    "ifsc": r"\bifsc\b|(?:electronic\s+)?routing\s+(?:code|number|identifier)",
    "account_number": r"\baccount\s*(?:number|no\.?|#|:|bearing|is|ending)|\ba/c\s*(?:no\.?|number|#|:)|\baccount\s+[0-9]|\baccount\b.{0,65}\b(?:number|bears)\b",
}
IRRELEVANT = r"\b(?:micr|telephone|phone|mobile|reference|ref\.?|invoice|customer\s*id|cif|transaction|supplier|director|unrelated|sample|example|previous|old)\b"


def scan(pages):
    found = {key: [] for key in IDENTIFIERS}
    for page, text in enumerate(pages, 1):
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        for index, line in enumerate(lines):
            for key, pattern in IDENTIFIERS.items():
                for match in re.finditer(pattern, line):
                    # Nearest clause and immediately preceding label: never borrow
                    # an account role from another table row or unrelated number.
                    prefix = line[: match.start()]
                    clause = re.split(r"[;\n]", prefix)[-1]
                    context = clause + line[match.start() : match.end() + 65]
                    if not prefix.strip(" |:=") and index:
                        context = lines[index - 1] + "\n" + context
                    positive = list(re.finditer(ROLE[key], context, re.I))
                    negative = list(re.finditer(IRRELEVANT, context, re.I))
                    before = context.casefold().find(match.group().casefold())
                    pos = max(
                        (m.start() for m in positive if m.start() <= before), default=-1
                    )
                    neg = max(
                        (m.start() for m in negative if m.start() <= before), default=-1
                    )
                    relevant = pos >= 0 and pos > neg
                    # A referenced other entity's PAN is not the applicant's PAN.
                    if key == "pan" and re.search(
                        r"(?:supplier|director|customer|unrelated).{0,24}(?:pan|permanent)",
                        context,
                        re.I,
                    ):
                        relevant = False
                    found[key].append(
                        dict(
                            value=match.group().upper(),
                            page=page,
                            quote=context.strip(),
                            role=key if relevant else "irrelevant_or_unresolved",
                            authoritative=relevant,
                        )
                    )
    return found


def enforce(doc, pages):
    """Never let either extractor arbitrate contradictory authoritative IDs."""
    scanned = scan(pages)
    doc.candidates = scanned
    for key, entries in scanned.items():
        if doc.fields.get("document_type") and key not in doc.fields:
            continue
        values = {e["value"] for e in entries if e["authoritative"]}
        if len(values) > 1:
            doc.fields[key] = None
            doc.ambiguity[key] = "conflicting candidates"
            for mapping in (doc.raw_values, doc.pages, doc.quotes, doc.strategies):
                mapping.pop(key, None)
        elif doc.fields.get(key) and doc.fields[key].upper() not in values:
            # A regex-shaped ID is not evidence of its role.
            doc.fields[key] = None
            doc.ambiguity[key] = "ambiguous context"
    if any(v == "conflicting candidates" for v in doc.ambiguity.values()):
        doc.failure_type = "CONFLICT"
        doc.error = "; ".join(f"{k}: {v}" for k, v in doc.ambiguity.items())
    elif doc.ambiguity and not doc.error:
        doc.error = "; ".join(f"{k}: {v}" for k, v in doc.ambiguity.items())
    return doc


TYPE_SIGNALS = {
    "GST": r"goods\s*(?:and|&)\s*services\s*tax|gst\s+registration",
    "PAN": r"permanent\s+account\s+number|\bpan\b|corporate\s+tax\s+identity|income\s+tax",
    "BANK": r"\bifsc\b|\bbank\b|\baccount\b",
    "OTHER": r"purchase\s+order|\binvoice\b|delivery\s+note|\bquotation\b",
}


def classification_grounded(kind, evidence, pages):
    if not 1 <= len(evidence) <= 4:
        return False
    if kind == "AMBIGUOUS":
        return bool(evidence) and all(
            bool(e["quote"].strip())
            and len(e["quote"]) <= 600
            and e["page"] in pages
            and contains(e["quote"], pages[e["page"]])
            for e in evidence
        )
    return (
        1 <= len(evidence) <= 4
        and all(
            e["page"] in pages
            and e["quote"].strip()
            and len(e["quote"]) <= 600
            and contains(e["quote"], pages[e["page"]])
            for e in evidence
        )
        and (
            any(
                re.search(TYPE_SIGNALS[kind], source_text(e["quote"]), re.I)
                and not re.fullmatch(
                    r"(?:doc(?:ument)?\s*)?(?:ref(?:erence)?|file|certificate)\s*(?:no\.?|number)?[ :#-]*[A-Z0-9/_ .-]+",
                    source_text(e["quote"]),
                    re.I,
                )
                for e in evidence
            )
            or (kind == "GST" and gst_purpose_and_identity(evidence))
        )
    )


def gst_purpose_and_identity(evidence):
    # Classification only: labelled GST-shaped identity PLUS certificate purpose.
    # An identifier/reference alone never qualifies. Compliance checks remain downstream.
    quotes = [source_text(e["quote"]) for e in evidence]
    purpose = any(
        re.search(
            r"\bregistration certificate\b|\bcertificate of registration\b", q, re.I
        )
        for q in quotes
    )
    identity = any(
        re.search(
            r"\b(?:registration (?:no\.?|number)|gstin)\s*[:#-]?\s*[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][A-Z0-9]Z[A-Z0-9]\b",
            q,
            re.I,
        )
        for q in quotes
    )
    return purpose and identity
