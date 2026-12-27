"""Application capabilities and explicit procurement gate; local synthetic scope."""

import hashlib
import hmac
import os
import secrets
from contextlib import closing
from pathlib import Path
from .database import connect, initialize, now


def new_token() -> str:
    return secrets.token_urlsafe(32)


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def authorize(path: Path, application_id: str, token: str) -> None:
    initialize(path)
    with closing(connect(path)) as db:
        row = db.execute(
            "SELECT token_hash FROM application_access WHERE application_id=?",
            (application_id,),
        ).fetchone()
    if not row or not token or not hmac.compare_digest(row[0], digest(token)):
        raise PermissionError("Application reference or resume token is invalid.")


def issue_existing(path: Path, application_id: str) -> str:
    """Trusted local operator migration/recovery only. Never exposed in portal."""
    initialize(path)
    token = new_token()
    with closing(connect(path)) as db, db:
        if not db.execute(
            "SELECT 1 FROM applications WHERE application_id=?", (application_id,)
        ).fetchone():
            raise ValueError("Unknown application")
        db.execute(
            "INSERT INTO application_access VALUES(?,?,?) ON CONFLICT(application_id) DO UPDATE SET token_hash=excluded.token_hash,created_utc=excluded.created_utc",
            (application_id, digest(token), now()),
        )
    return token


def procurement(code: str) -> bool:
    expected = os.getenv("PROCUREMENT_ACCESS_CODE", "")
    return bool(
        expected and code and hmac.compare_digest(digest(expected), digest(code))
    )
