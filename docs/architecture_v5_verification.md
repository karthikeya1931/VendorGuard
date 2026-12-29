# Architecture v5 — actual offline verification

## Results

- Full command: `.vg\Scripts\python.exe -m pytest -q --cov=vendorguard --cov-report=term-missing`
- **216 tests passed in 61.70 seconds**. Five existing PyMuPDF/SWIG dependency
  deprecation warnings; no failed assertions.
- **92% statement coverage**: 2,566 statements, 203 missed. Not branch coverage.
- Ruff: all checks passed. Selected modified/new runtime and test files: **26 already
  formatted**. VS Code diagnostics checked separately.
- Original fixture verifier: **PASS — 13 PDFs, 15 pages, four GSTIN checksums,
  field evidence, watermarks, hashes and five case contracts**.
- New architecture regressions: **26 cases**. Existing M1–M4 and benchmark-evaluator
  tests remain in the full passing suite. No mocked response was represented as a
  live-provider result.
- Additional live provider requests during this task: **0**.

## New acceptance coverage

- Role-aware all-page PAN/account conflict detection; actual observed development
  failures plus independent synthetic examples; identical repeats and irrelevant IDs.
- Otherwise valid A1 workflows with a second conflicting PAN or bank account remain
  PENDING, route to human review and create no approved master record.
- Unknown readable classification fallback, all five classification outcomes, actual
  content-versus-slot mismatch, and unsupported classification evidence.
- One combined source-grounded BANK classification/extraction request; explicit null
  optional claims and strict rejection of extra response properties.
- Partial-cache resume that avoids PDF decoding, retains deterministic PAN evidence,
  resolves only the missing incorporation date and subsequently hits complete cache.
- Complete evidence remains reusable when pacing settings change.
- Sanitized RPM/TPM/daily/other restriction diagnostics; Retry-After/reset scheduling,
  daily-quota suppression for the next document, and cooldown after exhausted successful
  response headers. No unbounded sleep/retry.
- Invalid PDF never reaches semantic classification; configurable token/cost budgets.
- Existing tests continue to cover unsupported semantic claims, source grounding,
  API errors, version invalidation, transaction rollback, idempotency, authorization,
  corrected resubmission, review actions, persisted notifications and Streamlit views.

## Preservation and artifacts

Original deterministic JSON still matches its hash recorded in the old live run.
That original live log still contains **38 attempts**, not new traffic. A preservation
inventory is in [original_benchmark_fingerprints_v5.json](original_benchmark_fingerprints_v5.json).
Original result directories and original regression PDFs were not edited.

The new separate [development evaluation](../benchmark_results/development-v5-offline-20261228/results.json)
is explicitly labeled development, not independent holdout. It measured 82/185
present facts, 107/210 including null/ambiguity, 24/30 classification, three runtime-
complete documents, three warm complete-cache hits and zero API calls/master approvals.
Both observed contradictory-identifier failures withhold the value. This remains
incomplete extraction, not broad PDF support or success against a new unseen set.

Read [architecture and root causes](architecture_v5.md) and the separate
[policy audit](business_policy_audit.md). Material policy changes, new live evaluation
and deployment have not been performed. The proposed next live budget is a planning
proposal only, not an authorization.
