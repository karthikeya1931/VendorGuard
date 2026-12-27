# M3 incremental plan

Keep the existing runs, vendor_master and extraction_cache. Add applications,
application_versions, version_documents, submissions, notifications and
technical_failures with idempotent migration and legacy backfill.
Retain bounded synthetic PDF blobs so corrections can re-run the current
extractor rather than trusting obsolete evidence. None means keep the prior
document; empty bytes means missing. Stable UI submission tokens bind to form,
PDF hashes, target application and parent version. Identical retries return
the committed outcome; changed payload under a token is an error.

Processing stays outside the final write lock. BEGIN IMMEDIATE then checks
idempotency again, verifies the latest parent version, screens current master,
decides, and writes immutable version/run/documents/notification plus eligible
master atomically. On database failure, best-effort sanitized failure audit is
written separately. No approval is returned on failed commit.

Separate master controls: duplicate GSTIN, PAN across GSTINs (review, not fraud),
shared full account/IFSC across distinct identities (high-risk), existing approved
application identity change (review). Exclude the same application from normal
duplicate checks; this is not permission to change its approved tax identity.
Exact normalized name/PAN/GSTIN fictional registry match rejects only when those
identities have passed independent source and format checks.

Tests: ordered five cases, original history and notification preservation,
partial PDF replacement/cache behavior, stale policy with absent bytes,
idempotency/conflicting payload, parent-version concurrency, duplicate race,
rollback/failure audit, safe notifications, rejection precedence, old DB migration.
Existing no-token calls continue to mean genuinely new applications so prior
duplicate-regression tests retain their intent. UI always supplies a token.
No inbox/dashboard work in this milestone. No public deployment or Git push.
