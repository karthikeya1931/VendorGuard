"""Per-database extraction cache. No decision or form input enters this layer."""

import hashlib
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from dataclasses import asdict
from time import time
from .parser import extract, LABELS, required, SCHEMAS, canonical
from .schemas import Document
from .source_matching import contains, source_text
from .semantic import Settings, Client, assist, PROMPT

VERSION = "layout-5.3.schema-7"


def semantic_settings(cfg):
    values = asdict(cfg)
    return {
        k: values[k]
        for k in (
            "enabled",
            "model",
            "provider",
            "chars",
            "tokens",
            "document_tokens",
            "reasoning_effort",
        )
    }


def configuration(cfg: Settings, client: Client | None = None) -> str:
    return hashlib.sha256(
        json.dumps(
            [
                VERSION,
                PROMPT,
                LABELS,
                semantic_settings(cfg),
                os.getenv("MAX_PDF_PAGES", "5"),
                os.getenv("MAX_PDF_BYTES", "5242880"),
                client is not None,
            ],
            sort_keys=True,
        ).encode()
    ).hexdigest()


def supported(doc: Document, kind: str) -> bool:
    """Enforce the same shape and evidence contract on fresh and cached facts."""
    fields = dict(doc.fields)
    if doc.error or fields.pop("document_type", None) != kind:
        return False
    try:
        SCHEMAS[kind].model_validate(fields)
        for key, value in fields.items():
            if value is None and key not in required(kind):
                continue
            raw = doc.raw_values[key]
            if (
                not value
                or doc.pages[key] < 1
                or source_text(raw) not in source_text(doc.quotes[key])
                or canonical(key, raw) != value
            ):
                return False
    except (ValueError, KeyError):
        return False
    return True


def classified(doc: Document, kind: str) -> Document:
    text = doc.error.lower()
    if doc.classification == "OTHER" or (
        doc.fields.get("document_type") and doc.fields["document_type"] != kind
    ):
        doc.failure_type = "WRONG_TYPE"
        doc.error = "Wrong document type for required upload slot"
    elif doc.failure_type == "CONFLICT" or any(
        v == "conflicting candidates" for v in doc.ambiguity.values()
    ):
        doc.failure_type = "CONFLICT"
    elif not doc.error:
        return doc
    elif "(disabled)" in text:
        doc.failure_type = "UNCERTAIN"
    elif any(
        x in text
        for x in (
            "http 400",
            "http 401",
            "http 403",
            "http 404",
            "http 422",
            "unavailable",
            "configuration",
            "credentials",
        )
    ):
        doc.failure_type = "CONFIGURATION"
    elif any(
        x in text
        for x in (
            "timeout",
            "connection failure",
            "http 429",
            "http 408",
            "http 500",
            "http 502",
            "http 503",
            "http 504",
            "call budget",
        )
    ):
        doc.failure_type = "TRANSIENT"
    elif any(x in text for x in ("encrypted", "damaged", "unreadable", "signature")):
        doc.failure_type = "INVALID_FILE"
    elif "page count" in text or "oversized" in text:
        doc.failure_type = "LIMIT"
    elif "scanned" in text or "empty" in text:
        doc.failure_type = "SCANNED"
    elif any(v == "conflicting candidates" for v in doc.ambiguity.values()):
        doc.failure_type = "CONFLICT"
    elif doc.ambiguity and all(
        v == "explicitly absent" for v in doc.ambiguity.values()
    ):
        doc.failure_type = "MISSING_INFORMATION"
    else:
        doc.failure_type = "UNCERTAIN"
    return doc


def route(
    data: bytes,
    kind: str,
    path: Path,
    cfg: Settings,
    client: Client | None,
    budget: list[int],
) -> Document:
    if not data or len(data) > int(os.getenv("MAX_PDF_BYTES", "5242880")):
        return Document(
            error="Missing or oversized PDF",
            failure_type="MISSING" if not data else "LIMIT",
        )
    digest = hashlib.sha256(data).hexdigest()
    config = [
        VERSION,
        PROMPT,
        LABELS,
        semantic_settings(cfg),
        os.getenv("MAX_PDF_PAGES", "5"),
        client is not None,
        os.getenv("MAX_PDF_BYTES", "5242880"),
    ]
    key = hashlib.sha256(
        json.dumps([digest, kind, config], sort_keys=True).encode()
    ).hexdigest()
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS extraction_cache (key TEXT PRIMARY KEY, document TEXT NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS partial_extraction_cache(key TEXT PRIMARY KEY, document TEXT NOT NULL, pages TEXT NOT NULL)"
        )
        row = db.execute(
            "SELECT document FROM extraction_cache WHERE key=?", (key,)
        ).fetchone()
        if row:
            try:
                doc = Document.model_validate_json(row[0])
            except ValueError:
                doc = Document(error="Invalid cached extraction")
            if (
                doc.digest == digest
                and doc.fields.get("document_type") == kind
                and supported(doc, kind)
            ):
                doc.cache_hit = True
                doc.llm_calls = 0
                doc.tokens = None
                doc.llm_ms = 0
                doc.api_attempts = []
                doc.cache_reason = "validated_complete"
                doc.complete = True
                return doc
        partial = db.execute(
            "SELECT document,pages FROM partial_extraction_cache WHERE key=?", (key,)
        ).fetchone()
    pages = []
    doc = None
    if partial:
        try:
            saved = Document.model_validate_json(partial[0])
            source = json.loads(partial[1])
            if (
                saved.digest == digest
                and isinstance(source, list)
                and all(isinstance(p, str) for p in source)
            ):
                # Verify each retained fact against its original text, not just its quote.
                valid = True
                for field, value in saved.fields.items():
                    if value is None or field == "document_type":
                        continue
                    quote = saved.quotes.get(field, "")
                    page = saved.pages.get(field, 0)
                    if (
                        not quote
                        or not 1 <= page <= len(source)
                        or not contains(quote, source[page - 1])
                        or source_text(saved.raw_values.get(field, ""))
                        not in source_text(quote)
                        or canonical(field, saved.raw_values.get(field, "")) != value
                    ):
                        valid = False
                if valid:
                    doc, pages = saved, source
                    doc.partial_cache_hit = True
                    doc.cache_reason = "validated_partial_resume"
                    doc.llm_calls, doc.tokens, doc.llm_ms, doc.api_attempts = (
                        0,
                        None,
                        0,
                        [],
                    )
                    if doc.retry_not_before > time():
                        doc.error = "provider timeout/rate limit; retry scheduled"
                        return classified(doc, kind)
                    doc.error = (
                        "; ".join(f"{k}: {v}" for k, v in doc.ambiguity.items())
                        or "Unresolved document classification"
                    )
                    doc.failure_type = ""
        except (ValueError, KeyError, TypeError):
            doc = None
    if doc is None:
        doc = extract(data, source=pages)
    doc.extractor_version = VERSION
    if not pages:
        return classified(doc, kind)
    from .evidence import enforce
    from .document_ai import interpret

    enforce(doc, pages)
    actual = doc.fields.get("document_type")
    conflicts = any(v == "conflicting candidates" for v in doc.ambiguity.values())
    if doc.classification == "OTHER" or (actual and actual != kind):
        return classified(doc, kind)
    if doc.error and not conflicts:
        missing = (
            required(actual) & {k for k in required(actual) if not doc.fields.get(k)}
            if actual
            else set()
        )
        if (
            not actual
            or len(missing) > 1
            or any(k not in required(actual) for k in doc.ambiguity)
        ):
            interpret(doc, pages, cfg, client, budget)
        else:
            assist(doc, pages, cfg, client, budget)
    enforce(doc, pages)
    doc.complete = supported(doc, kind)
    if supported(doc, kind):
        with closing(sqlite3.connect(path, timeout=5)) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO extraction_cache VALUES (?,?)",
                (key, doc.model_dump_json()),
            )
    elif not doc.error:
        doc.error = "Unsupported extraction evidence"
    if not doc.complete:
        # Partial evidence is not a successful extraction or a cached decision.
        with closing(sqlite3.connect(path, timeout=5)) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO partial_extraction_cache VALUES(?,?,?)",
                (key, doc.model_dump_json(), json.dumps(pages)),
            )
    return classified(doc, kind)
