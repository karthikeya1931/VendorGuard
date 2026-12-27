"""Per-database extraction cache. No decision or form input enters this layer."""

import hashlib
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from dataclasses import asdict
from .parser import extract, LABELS, required, SCHEMAS, canonical
from .schemas import Document
from .semantic import Settings, Client, assist, PROMPT

VERSION = "layout-4.3.schema-3"


def configuration(cfg: Settings, client: Client | None = None) -> str:
    return hashlib.sha256(
        json.dumps(
            [
                VERSION,
                PROMPT,
                LABELS,
                asdict(cfg),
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
                or " ".join(raw.split()) not in " ".join(doc.quotes[key].split())
                or canonical(key, raw) != value
            ):
                return False
    except (ValueError, KeyError):
        return False
    return True


def classified(doc: Document, kind: str) -> Document:
    text = doc.error.lower()
    if doc.fields.get("document_type") and doc.fields["document_type"] != kind:
        doc.failure_type = "WRONG_TYPE"
        doc.error = "Wrong document type for required upload slot"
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
        asdict(cfg),
        os.getenv("MAX_PDF_PAGES", "5"),
        client is not None,
    ]
    key = hashlib.sha256(
        json.dumps([digest, kind, config], sort_keys=True).encode()
    ).hexdigest()
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS extraction_cache (key TEXT PRIMARY KEY, document TEXT NOT NULL)"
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
                return doc
    pages = []
    doc = extract(data, source=pages)
    doc.extractor_version = VERSION
    if doc.fields.get("document_type") != kind:
        return classified(doc, kind)
    if doc.error:
        assist(doc, pages, cfg, client, budget)
    if supported(doc, kind):
        with closing(sqlite3.connect(path, timeout=5)) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO extraction_cache VALUES (?,?)",
                (key, doc.model_dump_json()),
            )
    elif not doc.error:
        doc.error = "Unsupported extraction evidence"
    return classified(doc, kind)
