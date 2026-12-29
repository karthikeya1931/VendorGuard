"""SQLite M3 additive migration. Existing audit snapshots are never rewritten."""

import json
import sqlite3
import re
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

LEGACY = """
CREATE TABLE IF NOT EXISTS runs(
 run_id TEXT PRIMARY KEY, application_id TEXT NOT NULL, version INTEGER NOT NULL,
 submitted_utc TEXT NOT NULL, completed_utc TEXT NOT NULL, policy TEXT NOT NULL,
 technical_status TEXT NOT NULL,status TEXT NOT NULL, snapshot TEXT NOT NULL,
 rules TEXT NOT NULL,message TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS vendor_master(
 vendor_id TEXT PRIMARY KEY,run_id TEXT UNIQUE REFERENCES runs(run_id),
 legal_name TEXT NOT NULL,pan TEXT NOT NULL,gstin TEXT NOT NULL UNIQUE,
 account_number TEXT NOT NULL,ifsc TEXT NOT NULL);
"""
ADDITIONS = """
CREATE TABLE IF NOT EXISTS applications(
 application_id TEXT PRIMARY KEY,created_utc TEXT NOT NULL,
 latest_version INTEGER NOT NULL,status TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS application_versions(
 application_id TEXT NOT NULL REFERENCES applications(application_id),
 version INTEGER NOT NULL,parent_version INTEGER,
 run_id TEXT NOT NULL UNIQUE REFERENCES runs(run_id),
 input_json TEXT NOT NULL,submitted_utc TEXT NOT NULL,
 PRIMARY KEY(application_id,version));
CREATE TABLE IF NOT EXISTS version_documents(
 application_id TEXT NOT NULL,version INTEGER NOT NULL,kind TEXT NOT NULL,
 digest TEXT NOT NULL,pdf BLOB,extraction_json TEXT NOT NULL,
 PRIMARY KEY(application_id,version,kind),
 FOREIGN KEY(application_id,version) REFERENCES application_versions(application_id,version));
CREATE TABLE IF NOT EXISTS submissions(
 submission_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,outcome_json TEXT NOT NULL,
 run_id TEXT NOT NULL REFERENCES runs(run_id));
CREATE TABLE IF NOT EXISTS notifications(
 notification_id TEXT PRIMARY KEY,application_id TEXT NOT NULL,version INTEGER NOT NULL,
 run_id TEXT NOT NULL UNIQUE REFERENCES runs(run_id),reason_codes TEXT NOT NULL,
 actions TEXT NOT NULL,message TEXT NOT NULL,channel TEXT NOT NULL CHECK(channel='in_app'),
 delivery_state TEXT NOT NULL CHECK(delivery_state='available'),created_utc TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS prohibited_vendors(
 legal_name TEXT NOT NULL,pan TEXT NOT NULL,gstin TEXT NOT NULL,
 policy_reason TEXT NOT NULL,PRIMARY KEY(legal_name,pan,gstin));
CREATE TABLE IF NOT EXISTS technical_failures(
 failure_id TEXT PRIMARY KEY,run_id TEXT NOT NULL,application_id TEXT,
 error_category TEXT NOT NULL,created_utc TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS master_pan ON vendor_master(pan);
CREATE INDEX IF NOT EXISTS master_bank ON vendor_master(account_number,ifsc);
CREATE INDEX IF NOT EXISTS runs_application ON runs(application_id,version);
CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS application_access(
 application_id TEXT PRIMARY KEY REFERENCES applications(application_id),
 token_hash TEXT NOT NULL,created_utc TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS review_previews(
 preview_hash TEXT PRIMARY KEY,created_utc TEXT NOT NULL,
 details_json TEXT NOT NULL,run_id TEXT UNIQUE REFERENCES runs(run_id));
CREATE TABLE IF NOT EXISTS email_attempts(
 run_id TEXT NOT NULL REFERENCES runs(run_id),attempt INTEGER NOT NULL,
 started_utc TEXT NOT NULL,completed_utc TEXT,state TEXT NOT NULL,error_category TEXT,
 PRIMARY KEY(run_id,attempt));
CREATE TABLE IF NOT EXISTS email_outbox(
 run_id TEXT PRIMARY KEY REFERENCES runs(run_id),recipient TEXT NOT NULL,
 subject TEXT NOT NULL,body TEXT NOT NULL,status TEXT NOT NULL,
 attempts INTEGER NOT NULL DEFAULT 0,error_category TEXT,
 created_utc TEXT NOT NULL,updated_utc TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS run_issues(
 run_id TEXT NOT NULL REFERENCES runs(run_id),issue_id TEXT NOT NULL,
 issue_json TEXT NOT NULL,PRIMARY KEY(run_id,issue_id));
CREATE TABLE IF NOT EXISTS issue_events(
 event_id TEXT PRIMARY KEY,application_id TEXT NOT NULL,issue_id TEXT NOT NULL,
 run_id TEXT NOT NULL REFERENCES runs(run_id),event TEXT NOT NULL,
 details_json TEXT NOT NULL,created_utc TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS review_actions(
 action_id TEXT PRIMARY KEY,application_id TEXT NOT NULL,version INTEGER NOT NULL,
 based_on_run TEXT NOT NULL,actor TEXT NOT NULL,action TEXT NOT NULL,
 issue_id TEXT,details_json TEXT NOT NULL,run_id TEXT NOT NULL REFERENCES runs(run_id),
 created_utc TEXT NOT NULL);
"""


def now() -> str:
    return datetime.now(UTC).isoformat()


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=10)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=10000")
    return db


def migrate_runs(db: sqlite3.Connection, path: Path) -> None:
    sql = db.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='runs'"
    ).fetchone()[0]
    if "UNIQUE(application_id,version)" not in "".join(sql.split()):
        return
    # SQLite backup uses the live database API, so WAL data is included.
    backup = path.with_name(path.stem + ".before-resolution-migration.db")
    if not backup.exists():
        with closing(sqlite3.connect(backup)) as dest:
            db.backup(dest)
    extras = [
        r[0]
        for r in db.execute(
            "SELECT sql FROM sqlite_master WHERE tbl_name='runs' AND type IN ('trigger','index') AND sql IS NOT NULL"
        )
    ]
    db.execute("PRAGMA foreign_keys=OFF")
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            # Another connection may have migrated while this connection waited.
            current = db.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='runs'"
            ).fetchone()[0]
            if "UNIQUE(application_id,version)" in "".join(current.split()):
                create = re.sub(
                    r",?\s*UNIQUE\s*\(\s*application_id\s*,\s*version\s*\)", "", current
                )
                create = create.replace("TABLE runs", "TABLE runs_rebuilt", 1)
                db.execute(create)
                db.execute("INSERT INTO runs_rebuilt SELECT * FROM runs")
                db.execute("DROP TABLE runs")
                db.execute("ALTER TABLE runs_rebuilt RENAME TO runs")
                for statement in extras:
                    db.execute(statement)
            if db.execute("PRAGMA foreign_key_check").fetchall():
                raise sqlite3.IntegrityError("Migration foreign key check failed")
    finally:
        db.execute("PRAGMA foreign_keys=ON")


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(LEGACY + ADDITIONS)
        migrate_runs(db, path)
        from .issues import derive, persist
        from .schemas import RuleResult

        with db:
            # Add derived metadata without modifying any original run/decision.
            db.execute("BEGIN IMMEDIATE")
            for run_id, app, snapshot, checks in db.execute(
                "SELECT run_id,application_id,snapshot,rules FROM runs "
                "WHERE NOT EXISTS(SELECT 1 FROM run_issues i WHERE i.run_id=runs.run_id)"
            ).fetchall():
                issues = derive(
                    app,
                    [RuleResult.model_validate(r) for r in json.loads(checks)],
                    json.loads(snapshot),
                )
                persist(db, app, run_id, issues, [])
            for table in ("run_issues", "issue_events", "review_actions"):
                for operation in ("UPDATE", "DELETE"):
                    db.execute(
                        f"CREATE TRIGGER IF NOT EXISTS immutable_{table}_{operation.lower()} BEFORE {operation} ON {table} BEGIN SELECT RAISE(ABORT,'Immutable audit record'); END"
                    )
        with db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM schema_migrations WHERE version=3").fetchone():
                return
            rows = db.execute(
                "SELECT application_id,version,run_id,submitted_utc,status,snapshot FROM runs ORDER BY version"
            ).fetchall()
            for app, version, run, stamp, status, snapshot in rows:
                form = json.loads(snapshot).get("form", {})
                db.execute(
                    "INSERT OR IGNORE INTO applications VALUES(?,?,?,?)",
                    (app, stamp, version, status),
                )
                db.execute(
                    "UPDATE applications SET latest_version=?,status=? WHERE application_id=? AND latest_version<=?",
                    (version, status, app, version),
                )
                db.execute(
                    "INSERT OR IGNORE INTO application_versions VALUES(?,?,?,?,?,?)",
                    (
                        app,
                        version,
                        version - 1 if version > 1 else None,
                        run,
                        json.dumps(form),
                        stamp,
                    ),
                )
            # Legacy PDFs were not retained. Corrections must re-upload them.
            db.execute("INSERT INTO schema_migrations VALUES(3)")
            for table in (
                "runs",
                "application_versions",
                "version_documents",
                "notifications",
            ):
                for operation in ("UPDATE", "DELETE"):
                    db.execute(
                        f"CREATE TRIGGER IF NOT EXISTS immutable_{table}_{operation.lower()} BEFORE {operation} ON {table} BEGIN SELECT RAISE(ABORT,'Immutable audit record'); END"
                    )


def prior(path: Path, app: str, version: int) -> tuple[dict, list[bytes | None]]:
    with closing(connect(path)) as db:
        row = db.execute(
            "SELECT input_json FROM application_versions WHERE application_id=? AND version=?",
            (app, version),
        ).fetchone()
        if not row:
            raise ValueError("Application/version not found")
        docs = dict(
            db.execute(
                "SELECT kind,pdf FROM version_documents WHERE application_id=? AND version=?",
                (app, version),
            ).fetchall()
        )
    from .parser import TYPES

    return json.loads(row[0]), [docs.get(kind) for kind in TYPES]


def add_prohibited(
    path: Path,
    legal_name: str,
    pan: str,
    gstin: str,
    reason: str = "Fictional internal procurement exclusion",
) -> None:
    """Explicit local synthetic-demo registry administration, not sanctions data."""
    from .validators import normalize

    initialize(path)
    with closing(connect(path)) as db, db:
        db.execute(
            "INSERT OR REPLACE INTO prohibited_vendors VALUES(?,?,?,?)",
            (
                normalize("legal_name", legal_name),
                normalize("pan", pan),
                normalize("gstin", gstin),
                reason,
            ),
        )
