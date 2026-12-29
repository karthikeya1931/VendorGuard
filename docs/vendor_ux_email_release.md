# Targeted vendor UX and SMTP release

## Scope and file inventory

- `app.py`: concise demonstration notice with expandable authenticity limitations.
- `vendorguard/presentation.py`: pure vendor-safe status, newline and timestamp presentation.
- `vendorguard/ui.py`: one prominent status, actionable corrections only, compact notification timeline, hidden retrieval credentials after authorization, procurement-only evidence/rules/history/telemetry and email retry/audit.
- `vendorguard/email_delivery.py`: existing outbox/SMTP extended with safe templates, HTML/plain alternatives, configuration aliases, persistent attempts and authorized bounded retry.
- `vendorguard/database.py`: additive `email_attempts` table; no historical snapshots overwritten.
- `vendorguard/workflow.py`: existing transactional enqueue now receives actual issues, contact name and corrected-submission event. Dispatch remains after commit.
- `.env.example`, `docker-compose.yml`: configuration placeholders, explicit deployment email opt-in.
- `tests/test_email_delivery.py`: existing assertions updated for multipart messages and intentional removal of emailed private tokens.
- `tests/test_vendor_ux_email.py`: focused status, authorization, confidentiality, delivery and retry regressions.
- `docs/email.md`, this report and README link: configuration and operational instructions.

No extraction prompts, models, aliases, evidence validators or business rules changed. Existing benchmark files and source fixtures are preserved.

## Vendor experience

Approved / Action required / Under review / Processing delayed / Not approved are presentation labels, not new database decisions. Mixed cases list only vendor-owned actions and separately mention review without exposing internal reasons. Targeted correction retains unaffected PDFs. Detailed audit data remains in the authenticated procurement dashboard. Status/notification history no longer repeats long decision messages, raw rules, UUID/run IDs, or source JSON.

The existing full application identifier is retained once in a copyable reference section for retrieval compatibility. A short reference was deliberately not introduced in this focused change; resume-token authorization is unchanged. The private token is displayed in a collapsed save/copy section after submission, never in a URL or email. Store it privately; procurement can use existing authorized token recovery if lost.

## Delivery semantics and reliability

Business decision, in-app notification and one outbox event per committed run are atomic. Corrected submissions are identified in the same decision email (not a second duplicate email); reviewer changes generate their own committed-run notification. Post-commit synchronous SMTP is bounded by the configured connection timeout. There is no background worker or autonomous retry scheduler.

Outbox states: pending; sending; accepted (SMTP acceptance only); failed; unknown (ambiguous outcome); not_configured (disabled/incomplete configuration); demo_address (reserved sample recipient). Each actual attempt has a durable start, completion/state and sanitized error category. A crash during sending remains uncertain and is not automatically resent. Accepted and uncertain messages cannot be retried; procurement may explicitly retry failed/not-configured events, with at most three transport attempts per event. SQL claims and stable Message-ID prevent ordinary rerun/concurrent duplicate sends. SMTP cannot provide exactly-once inbox delivery.

In-app messages survive email failures. No attachments, full tax/bank identifiers, other-vendor identities, internal codes, raw exceptions or token-bearing links are generated. HTML escapes contact/instruction text. Legacy persisted messages/evidence are not rewritten. Old outbox entries retain their original template; only new events use the revised concise template.

## Verification and limitations

All SMTP tests are mocked. No live email recipient or credentials were exercised. A separately approved test to an explicitly named recipient is still required before claiming operational email delivery. Paid inference, deployment and push remain disabled/unperformed. See `ux_email_tests.txt` for the final full-suite output.

Browser testing uses an isolated local database with EMAIL_ENABLED=false and LLM_ENABLED=false. Screenshots must not show expanded resume tokens or procurement access codes. A valid before screenshot was not retained from the original interface; do not reconstruct one and call it historical evidence.


## Final measured results

- Full regression suite: **362 passed**, five existing SWIG warnings, **92% statement coverage**, 66.59 seconds.
- Ruff lint and formatting: passed; 67 files formatted.
- Original fixture integrity: passed, 13 PDFs / 15 pages / four GSTIN checksums / five case contracts.
- Historical/development/independent source integrity: 121 checked fingerprints, zero mismatches.
- Accepted production freeze comparison: only database.py, email_delivery.py, ui.py and workflow.py differ; changes are the authorized additive email/UI integration. No extraction/policy files changed.
- Candidate secret-signature scan: no findings. No live email, paid inference, push or deployment.
- Browser: original A1 PDFs through extraction, confirmation and committed APPROVED; tracking showed exactly one approval message, no credential-entry form after retrieval and no detailed unresolved-control panel. EMAIL_ENABLED=false and LLM_ENABLED=false; isolated data/ux-email-browser.db.
- [Approved screen](screenshots/vendor-approved-after.png) and [tracking screen](screenshots/vendor-tracking-after.png), with tokens collapsed. A before screenshot is unavailable; no fabricated comparison is supplied.

The full UUID is intentionally retained as the copyable retrieval reference, not repeated in headings/history. A shorter alias is deferred to avoid retrieval/database changes. In-app event history and decision snapshots remain unchanged. No new live delivery success is claimed; configure SMTP and approve an exact recipient before the acceptance test described in [email instructions](email.md).
