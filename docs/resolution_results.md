# M4 resolution extension — execution report

Completed locally on 2026-12-28. No next-milestone work or Git push.

## Actual verification

| Check | Observed result |
|---|---|
| `.vg\Scripts\python.exe -m pytest -q --cov=vendorguard --cov-report=term-missing` | **183 passed**, 5 dependency deprecation warnings, **62.03 seconds** |
| Statement coverage | **92%**; 2,132 statements, 162 not executed |
| `.vg\Scripts\python.exe -m ruff check .` | All checks passed |
| `.vg\Scripts\python.exe -m ruff format --check vendorguard tests` | 31 files already formatted |
| Fixture verification script | PASS: **13 PDFs, 15 pages**, 4 GSTIN checksums, field evidence, watermarks, hashes, 5 case contracts |
| Git whitespace check | Passed; only Windows LF/CRLF notices |
| Local server health | `http://127.0.0.1:8504/_stcore/health` returned `ok` |
| Secret hygiene | Local configured secrets not present in changed deliverables; ignored environment, database and environment-runtime paths verified |

The five warnings come from PyMuPDF's SWIG dependency types (`SwigPyPacked`,
`SwigPyObject`, `swigvarlink`), not failed business assertions.
This is statement coverage, not branch coverage. Test-suite duration is **not** an
application-latency or live-provider-performance claim.

### Ordered fixture acceptance (isolated database)

| Execution | Verified result |
|---|---|
| A1 | APPROVED; zero semantic API attempts |
| B1 | APPROVED using an injected, source-grounded semantic response |
| C1 | PENDING with corporate PAN correction |
| C2 | APPROVED; same application as C1, version 2; GST/bank cache hits, PAN re-extracted |
| D1 after A1 | PENDING, HIGH_RISK_MANUAL_REVIEW, shared bank account |
| Separate fictional prohibited identity | REJECTED |

The ordered-sequence test asserts **3 approved master records, 4 applications,
5 submitted versions, 5 verification runs and 5 notifications**, plus no foreign-key
errors. Pending/rejected cases create no approved master record.
Normal tests make **no live Groq calls**; injected responses/failures are explicitly
test doubles. Existing live verification reports remain separate. No new live Groq,
SMTP delivery or inbox-delivery benchmark is claimed for this extension.

### New acceptance coverage

36 new executed cases cover:

- Rule-level missing/wrong/unreadable/scanned/limit/explicit-absence/uncertainty/
  conflict/transient/configuration routing.
- Real wrong-type and missing-PDF extraction, PAN-only correction, contact-only
  correction, authorized retrieval and backend action restrictions.
- Same-version retry with actual injected timeout attempts, idempotent replay,
  administrator recovery from an injected HTTP 401, no unnecessary reupload.
- Reviewer authorization, mandatory-control bypass refusal, correction requests,
  evidence-scoped flag resolution, configured-policy rejection and audit persistence.
- Stale/concurrent actions, transaction rollback without partial audit/master writes,
  real legacy-constraint migration with backup and intact records/foreign keys.
- Combined PAN/bank/contact issues, partial correction, clarification hand-back,
  scope invalidation after changed document bytes or current master facts.
- Partial fictional-registry identity relationship routed to human review rather
  than automatic rejection; exact verified identity control remains independent.
- Dashboard latest-run metrics and actual Streamlit human-only views, PAN-only
  upload visibility, and procurement retain-pending action.

Existing UI repeated-click tests now also check that committed results remove the
submission button. Backend idempotency tests still verify repeated requests. The
previous test allowing ordinary resubmission of an approved application was changed
to assert refusal: that old behavior directly contradicts the newly requested closed
application policy. All existing five-case business outcomes are preserved.

## Created files

- [issues.py](../vendorguard/issues.py): action routing, summaries, permission checks,
  persisted issue snapshots and lifecycle events.
- [reviewer.py](../vendorguard/reviewer.py): restricted inspection, scoped actions,
  current-evidence revalidation and audited execution.
- [test_resolution.py](../tests/test_resolution.py): new regression/acceptance cases.
- [resolution_workflow.md](resolution_workflow.md): complete matrix, execution
  architecture, assumptions, state transitions, migration and manual demonstration.
- This report.

## Modified files

| File | Change |
|---|---|
| [schemas.py](../vendorguard/schemas.py) | Typed issues, document failure classification, technical state and clarification |
| [database.py](../vendorguard/database.py) | Backup/rebuild migration, additive immutable issue/action tables and metadata backfill |
| [workflow.py](../vendorguard/workflow.py) | Current-run concurrency guard, retry/review execution, permissions and atomic issue/action persistence |
| [portal.py](../vendorguard/portal.py) | Protected restricted correction previews, retries and run-specific communication/history |
| [ui.py](../vendorguard/ui.py) | Action-driven vendor controls, closed results, human-review queue and administrator service queue |
| [reporting.py](../vendorguard/reporting.py) | Latest-run aggregation, independent categories and restricted queues |
| [communication.py](../vendorguard/communication.py) | Deterministic specific documents/fields, human/system notices and closed-policy wording |
| [parser.py](../vendorguard/parser.py) | Explicitly absent source values distinct from failed location; competing actual value remains conflict |
| [router.py](../vendorguard/router.py) | Versioned failure taxonomy, wrong-type diagnostics and technical/source distinctions |
| [semantic.py](../vendorguard/semantic.py) | Disabled fallback distinguished from invalid service configuration |
| [validators.py](../vendorguard/validators.py) | Mandatory reviewer/policy controls and confirmed-policy rejection precedence |
| [screening.py](../vendorguard/screening.py) | Partial fictional-registry relationship review separate from exact-match prohibition |
| [test_m3.py](../tests/test_m3.py) | Approved application closure assertion |
| [test_m4.py](../tests/test_m4.py) | Closed-result UI assertion; duplicate request intent retained |
| [.env.example](../.env.example) | Non-secret source-priority and rejection-policy settings |
| [README.md](../README.md), [m4.md](m4.md) | Current review/email capabilities and documentation links |

No dependencies added. No dataset changes. Unrelated user-added prompt/settings
files were not included in the checkpoint. Secrets and databases remain ignored.

## Run and demonstrate

Use the already running [local application](http://127.0.0.1:8504/), or, if stopped:

```powershell
Set-Location 'C:\study material\ZAMP AI assignment'
.\.vg\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8504 --server.maxUploadSize 5
```

Do not start a second process on the same occupied port. Keep the terminal open.
The VS Code demo task selects `data/m4-demo.db`; direct launch uses configured
`DB_PATH`. For a fresh ordered sequence, select a **new** database path before launch,
without deleting an existing DB. Never overwrite local credentials from the example.

Follow [the manual verification steps](resolution_workflow.md#manual-verification)
for PAN-only C1→C2, D1 human review, reviewer actions and technical recovery.

## Key limitations and policy decisions

Shared-code procurement restriction is a demo control, not production identity or
role management. Reviewer identity/evidence are entered by the trusted operator;
this is not external investigation automation. No mandatory identity/tax/document
override, appeal/reopening, OCR, background queue or real-world sanctions screening.

Specific automatic PAN correction uses the documented configurable GST source-priority
assumption, not independent government verification. Set `TAX_ANCHOR=review` for
conservative human investigation when that policy is inappropriate. Only three
explicit review flags can be resolved; grants expire on changed relevant evidence.

The full decision/action matrix, supported transitions, migration strategy and
remaining limitations are in [the architecture handover](resolution_workflow.md).
