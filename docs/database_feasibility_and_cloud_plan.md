# Database feasibility — deadline-first assessment

Checked 29 December 2026. **Assessment only: no migration, remote database, account or external resource was created.** Estimates below are engineering estimates from repository inspection, not measured migration durations or vendor guarantees.

## Recommendation

For the January 1 assignment, retain SQLite for a **clearly disposable Streamlit Community Cloud demonstration**, with the existing local Docker volume as the reliable demonstration fallback. This preserves the already verified business workflow and avoids a late concurrency rewrite. Community Cloud explicitly does not guarantee local-file persistence; records, authorization tokens/hashes, PDFs, cache entries, notifications and outbox history may disappear. Do not promise applications survive sleep/restarts/redeployment. [Streamlit storage documentation](https://docs.streamlit.io/develop/concepts/connections/connecting-to-data)

If durable free-tier storage is mandatory, the first candidate is **Turso Cloud with the libSQL engine**, conditional on a small compatibility spike proving remote write-transaction behavior. Do not substitute the newer Turso engine or local-first replica synchronization without review. PostgreSQL is a larger migration than this deadline warrants.

## Available options and published allowances

| Option | Current published free offering / constraints | Python and app fit | Estimated effort |
|---|---|---|---|
| SQLite on Community Cloud | No separate DB charge; local storage is not durable. Cloud apps can sleep. | Existing Python 3.12 stdlib sqlite3; no migration. Best immediate demonstration, not a persistent service. | 0.5–1 hour after deployment approval/account access, including smoke tests |
| Turso / libSQL | Free plan lists 100 DBs, 5 GB storage, 500M monthly row reads, 10M writes, 3 GB sync and one-day point-in-time restore. Account/region entitlement not tested. | SQLite SQL is closest. Existing remote libSQL and newer Turso are different engine/driver choices. Published libsql package 0.1.11 has CPython 3.12 Linux and Windows wheels; installation/transactions in this app are not yet tested. | 0.5–1 day spike; approximately 2–4 engineer-days for adapter, migration/recovery and regression verification |
| Supabase PostgreSQL | Free: 500 MB DB/project; two active free projects; no automatic backups; projects pause after about a week of inactivity. | psycopg 3 works with Python 3.12. Use a real Postgres transaction, not separate REST table writes. Session pooler offers IPv4 connectivity where direct database addresses are IPv6-only. | Approximately 4–7 engineer-days |
| Neon PostgreSQL | Current published Free: 100 projects, 100 CU-hours/project/month, 1 GB DB storage/project, 20 GB aggregate storage and 5 GB public transfer/project/month. Quota exhaustion can suspend compute; scale-to-zero adds connection/wake-up considerations. | Python psycopg 3 supported. Same SQL/locking rewrite as Supabase; a pooled TLS connection needs transaction tests. | Approximately 4–7 engineer-days |

Sources: [Turso pricing](https://turso.tech/pricing), [Turso Python driver choices](https://docs.turso.tech/sdk/python/reference), [libsql distribution metadata/wheels](https://pypi.org/project/libsql/), [Supabase pricing](https://supabase.com/pricing), [Supabase free projects](https://supabase.com/kb/faqs/platform/database-only-cost), [Supabase connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres), [Neon pricing](https://neon.com/pricing), [Neon Python guide](https://neon.com/docs/guides/python), [Psycopg installation](https://www.psycopg.org/psycopg3/docs/basic/install.html). These are current published allowances, not a promise that the user's account has been provisioned or that services are outage-free. Reconfirm in the chosen provider console before signup/approval.

## Repository-specific compatibility audit

| Dependency | Current implementation / invariant | Remote libSQL assessment | PostgreSQL assessment |
|---|---|---|---|
| Connections | `database.connect()` uses sqlite3 plus a 10-second busy timeout; router opens separate sqlite3 connections directly. | Both paths need a common adapter. A DB_PATH string change is insufficient. | New driver, placeholders, exception mapping and connection lifecycle required. |
| SQL dialect | `?` parameters, TEXT JSON, BLOB PDFs, `INSERT OR IGNORE/REPLACE`, SQLite metadata queries. | Largely compatible SQL; verify remote driver tuple/BLOB binding and replacement behavior. | `%s` parameters, BYTEA, `ON CONFLICT`, catalog queries; preserve existing TEXT JSON semantics initially. |
| Transactions | Short final-screening transaction uses `BEGIN IMMEDIATE`; extraction occurs beforehand. Context managers commit/rollback. | Must prove all reads/writes share one primary remote transaction, not independent HTTP autocommits. Verify timeout, close and rollback semantics. | BEGIN IMMEDIATE is unsupported. Plain READ COMMITTED plus a GSTIN uniqueness constraint is not equivalent. |
| Concurrent screening | Master and fictional-policy screening occur inside the write transaction, before application/master/outbox commit. | Keep authoritative reads on the primary; stale embedded-replica reads cannot decide approval. Serialize writers or prove equivalent behavior. | Require suitable serialization/predicate protection or an explicit transaction-scoped screening lock, with safe conflict retries. Otherwise two distinct vendors can both pass a shared-account check before either inserts. |
| Uniqueness/FKs | GSTIN uniqueness, submission IDs, one outbox event/run, composite application-version/document keys and FK relations. | Validate FK enforcement on every relevant connection. Preserve exact constraints. | Preserve constraints and translate errors. Do not make shared-bank fields globally unique if existing policy permits a reviewer-controlled relationship. |
| History ordering | `rowid` selects latest run, issues, notifications and reviewer events. Multiple runs can share an application version. | Verify rowid semantics and ordering under remote concurrent inserts. | No SQLite rowid: explicit monotonic event/run sequence is needed. Sorting only by version, UUID or possibly tied timestamps is not equivalent. |
| Versioning/resubmission | Immutable submission snapshots and retained PDFs/extractions; corrected documents create version 2 under one ID. | Preserve atomic parent-version checks, retained evidence and stale-extraction re-upload requirements. | Same invariants; requires ordered history and row/transaction locking. |
| Extraction cache | Router owns complete and partial caches, versioned SHA keys, JSON/BLOB evidence and upserts. Never caches business decisions. | Include router in adapter work; preserve evidence validation/completeness, correct upsert and safe partial recovery. | Translate cache writes and binary/JSON conversion; no business-decision caching. |
| Email | Outbox created with decision; post-commit SMTP; BEGIN IMMEDIATE claim; stable event ID, bounded retries, uncertain sends not resent. | Network failure after commit must not cause duplicate sending or false non-commit assumptions. Test ambiguous outcomes and claim races. | Atomic compare-and-set/row locking and unknown-outcome handling required. Do not send SMTP inside a DB transaction. |
| Migrations/backups | WAL PRAGMA, executescript, sqlite_master checks, file backup API, table rebuild and immutable-audit triggers using RAISE(ABORT). | Local PRAGMAs/backup and rebuild routines are not automatically remote-safe. Use a controlled empty-remote bootstrap/export plan; prove trigger support. | New versioned DDL and trigger functions. sqlite3 backup is not a Postgres backup. |
| Exceptions | sqlite3.Error caught in workflow, portal/UI and email paths. | Driver exception classes need normalization; avoid losing technical audit records. | New exception adapter and rollback checks required. |
| Test assumptions | Existing tests directly inspect sqlite3 DBs and install SQLite rollback/immutability triggers. | Keep SQLite as default offline backend; add adapter/integration tests, not delete existing tests. | More tests need explicit backend variants. Preserve the original offline regression suite. |

The official Turso documentation distinguishes stable libSQL from the newer SQLite-compatible rewrite, and its Python reference distinguishes `libsql`, `pyturso` and `turso_serverless`. API resemblance does not certify this application's transactions or migration routines. A local file followed by a periodic push is **not** equivalent to durably committing the business decision remotely. [Engine distinction](https://docs.turso.tech/libsql), [Python quickstart and remote access](https://docs.turso.tech/sdk/python/quickstart)

Confirmed incompatibility: Turso Cloud documents `busy_timeout` and `journal_mode` as unsupported; the current app explicitly sets both. Its SQLite `application_id`/`user_version` PRAGMAs are read-only there, although VendorGuard already uses tables for application IDs and migration versions. Verify network request/frame limits and a maximum-size PDF BLOB round-trip in the spike; file-size acceptance must not be silently reduced to conceal a transport limitation. [Official Cloud limitations](https://docs.turso.tech/cloud/limitations)

## Likely affected files after a separately approved migration

- `database.py`: connection adapter, DDL, migrations, backup/recovery and audit triggers.
- `router.py`: direct SQLite connections, cache tables/upserts and partial evidence persistence.
- `workflow.py`: final screening transaction, conflict handling and commit recovery.
- `issues.py`, `portal.py`, `reporting.py`, `reviewer.py`: ordering, parameter style and latest-version queries.
- `access.py`: connection usage and retrieval/token-rotation integration verification.
- `email_delivery.py`: outbox claim semantics, exceptions and delivery-attempt concurrency.
- `ui.py`: backend-neutral technical error handling only, not another redesign.
- Locked dependencies, environment templates, migration/export tooling and backend integration tests.

Extraction prompts, aliases, source validators, model choice and business policy must remain unchanged.

## Acceptance gate before choosing remote persistence

1. Confirm exact provider engine/driver and Python 3.12 Linux/Windows installation.
2. Prove BEGIN/commit/rollback, FKs, uniqueness, immutable audit and binary PDF round-trip.
3. Race duplicate submissions, same GSTIN and shared-bank registrations across separate clients; no double approval or duplicate outbox send.
4. Interrupt network before and after commit; recover without claiming an uncommitted approval or replaying uncertain SMTP.
5. Run A1/B1/C1/C2/D1/prohibited cases, version retrieval and cache tests on isolated databases; mocked AI/email remain the normal regression mode.
6. Restart the hosting app and verify remote persistence and private-token authorization. Validate backups/export, quotas and service errors.

**Approval requested before any of this migration work or service provisioning.** A remote connection string alone will not make the current implementation persistent.
