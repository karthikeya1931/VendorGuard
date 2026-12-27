# VendorGuard changelog

## M4 resolution workflow — 2026-12-28

- Added persisted rule-level issues with independent vendor, procurement and system
  resolution categories; multiple issues can remain open together.
- Restricted correction uploads to explicitly requested documents and fields.
- Added same-version processing retries with separate verification-run history;
  corrected submissions increment the application version.
- Added authorized procurement evidence inspection, correction requests, scoped
  flag resolution, retain-pending actions and configured-policy rejection.
- Preserved mandatory identity/tax/document checks, current-state master screening,
  atomic decisions, immutable history and duplicate-click protection.
- Distinguished source absence, unreadable documents, extraction uncertainty,
  transient provider failures and administrator-owned configuration problems.
- Added partial fictional-registry identity review, separate from exact-match rejection.
- Closed ordinary correction/retry controls for approved and rejected applications.
- Added backup-backed SQLite migration and updated dashboard/notification history.
- Verification: 183 tests passed in 62.03 seconds, 92% statement coverage; Ruff,
  formatting and synthetic fixture integrity checks passed. No new live-provider
  accuracy or email-inbox-delivery claim.

See [architecture, full decision matrix and demo](docs/resolution_workflow.md) and
[execution results and complete file list](docs/resolution_results.md).

## Earlier development included in this push

- **M2/M2.1:** canonical multi-strategy extraction, evidence-grounded bounded Groq
  fallback, versioned extraction cache, field-aware context and GST date fixes;
  separate live verification evidence documented in [M2.1](docs/m21.md).
- **M3:** stable applications, immutable submitted versions and verification runs,
  idempotency, corrected resubmissions, distinct master-data checks, fictional
  prohibited-vendor policy, deterministic communications and transactional audit.
  See [M3](docs/m3.md).
- **M4:** document-first review/confirmation, contact validation, protected resume
  tokens, procurement metrics, notification inbox and synthetic sample loading.
  See [M4](docs/m4.md).
- **Email follow-up:** durable post-commit SMTP outbox, truthful delivery states and
  application receipts. SMTP acceptance does not establish inbox delivery.
  See [email configuration](docs/email.md).

Core stack remains Python, Streamlit, SQLite, PyMuPDF, Pydantic, RapidFuzz and Groq.
No OCR, RAG, new web framework or database was introduced. Synthetic-data scope and
documented demo authentication/source-priority limitations remain.
