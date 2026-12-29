# Extraction architecture v5 — offline implementation handover

## Scope

The former Claude holdout is now **development data**. Original deterministic and
live hybrid benchmark JSON/CSVs/reports/databases are preserved. Subsequent scores
against those documents are not independent holdout measurements. No new live API
requests, deployment, model switch, policy relaxation or next milestone work.

## Root causes established from prior evidence

1. Identifier acceptance relied on labelled candidates; the old semantic identifier
   uniqueness check ran only for LLM-filled fields. A deterministic first PAN/account
   value could survive a contradictory narrative mention. A quote containing a value
   did not prove its authoritative role or uniqueness.
2. Routing returned before semantic fallback whenever content classification failed.
   Twelve primary PDFs could not benefit from Groq at all.
3. Missing fields were handled, but broader uncertain-document interpretation was
   unavailable; unfamiliar labels, headings, multiline values and dates contributed.
4. Actual prior live evidence: 29/38 attempts returned 429. The saved records omitted
   provider headers/error bodies, so **RPM versus TPM versus daily cause is unknown**.
   It cannot now be recovered honestly. No new live diagnostic probes were made.
5. Cache audit opened old cold/warm DBs read-only: **four success rows each, all four
   keys matching**. Only complete runtime-supported results were cached. The other
   26 documents were incomplete, unknown, evidence-rejected or provider-failed. No
   persistence defect or mismatched warm keys was found in that experiment. The
   four runtime successes were not all ground-truth-correct, a separate association
   problem. Cache hit does not prove business approval or field accuracy.
6. Expected approvals conflict with frozen prototype policies; see
   [the separate policy audit](business_policy_audit.md). This work does not hide
   those failures by changing expectations or eligibility.

## Execution flow

```mermaid
flowchart TD
  A[PDF bytes + independently supplied upload slot] --> B[Versioned digest / complete or partial cache]
  B --> C[Safety checks / text and geometry decoded once if needed]
  C --> D[Configured aliases, layout reconstruction, deterministic classification]
  D --> E[Document-wide role-aware identifier scan]
  E --> F{Authoritative contradiction?}
  F -->|Yes| G[Withhold identifier / human review / no model arbitration]
  F -->|No| H{Unknown type or broad uncertainty?}
  H -->|Yes| I[One strict classify-and-extract request]
  H -->|Isolated mandatory field| J[Targeted semantic request]
  I --> K[Independent classification, source and candidate validation]
  J --> K
  K --> L[Re-scan all source pages / preserve candidate audit]
  L --> M[Compare detected type with slot]
  M --> N[Complete cache or explicit partial evidence / retry metadata]
  G --> O[Current deterministic rules and transactional master checks]
  N --> O
  O --> P[Commit decision, issue/action history, notification; then UI result]
```

### Independent evidence layer

[evidence.py](../vendorguard/evidence.py) scans every readable page for PAN/GSTIN/IFSC/
account-shaped candidates, stores source page/quote and classifies nearby roles.
Nearest label/clause helps separate references, MICR, customer IDs, phone numbers,
supplier/director PANs and unknown mentions. Identical repeats are consistent;
different values asserting the same authoritative role clear the selected field.
This executes before and after either extraction strategy, not just inside LLM code.
Human-review routing remains deterministic and the model is never asked to pick a
winner in confirmed contradictions. Shape alone does not establish a field's role.

This is a bounded heuristic semantic-role layer, not universal natural-language
understanding. Unrecognized or insufficiently contextual roles remain unresolved.
An adversarially obscure contradiction may still require stronger independent methods;
passing the two observed regressions is not proof of detecting every contradiction.

### Hybrid classification and extraction

[document_ai.py](../vendorguard/document_ai.py) supports GST, PAN, BANK, OTHER and
AMBIGUOUS with strict Pydantic schema and source classification evidence. Unknown
readable documents reach this path without successful deterministic classification.
The actual expected upload slot is **not sent as classification evidence**. The model
sees extracted source context and canonical requested-field names only, never form
values, master records, expected answers or desired decisions.

Broad mandatory uncertainty uses one combined request; isolated mandatory fields
retain the targeted path. Known valid deterministic fields are excluded from requested
changes. Structured document replies include detected type, classification quotes,
field claims with explicit null for unresolved requested fields, competing candidates,
1-based pages and exact quotations. Original deterministic candidates and all returned
semantic claims/rejection summaries remain in document JSON. Source quotes, raw-to-
canonical transformation and identifier roles are checked independently. Incompatible
deterministic and semantic classifications go to review, not silent replacement.

OTHER never enters compliance extraction; wrong recognized type enables replacement;
AMBIGUOUS remains review. Corrupt/encrypted/image-only inputs have no usable source
pages and never invoke the model. A failed business rule alone does not trigger AI.

### Deterministic generalization

[parser.py](../vendorguard/parser.py) adds longest configured label-prefix matching,
bounded multiline name/address reconstruction, bank-heading evidence, repeated-value
handling and explicit textual date formats. Reusable [aliases](../vendorguard/aliases.json)
cover general labels, not vendor names/filenames. Watermark-like content and bare
punctuation cannot be silently accepted as a field. Invalid/unreadable glyphs are
not automatically interpreted as a not-applicable expiry.

### Rate-aware execution and budgets

[execution.py](../vendorguard/execution.py) and the shared request function record
per-attempt latency/returned usage plus sanitized whitelisted rate headers/category:
RPM, TPM, DAILY_QUOTA, unknown-period request limit, OTHER or UNKNOWN. Raw provider
error prose, response bodies and credentials are not logged. Daily quotas stop retry;
long Retry-After/reset waits defer processing rather than blocking indefinitely.
Known cooldowns suppress subsequent documents for the same process/provider/model.

Eligible short transients use bounded exponential backoff with jitter; request pacing
defaults to ten real requests/minute per process/model. There is no parallel fan-out
inside a submission. Shared extraction-stage budgets bound attempts, estimated input/
output-token reservation, time and estimated expenditure; actual usage is retained
when returned. This is not an invoice guarantee, and provider failures may lack usage.
No automatic model switch. Defaults/configuration are in [.env.example](../.env.example).

Rate pacing/cooldown is process-local, not account-wide distributed scheduling.
Per-document deferred timestamps survive through the partial cache. A new process or
different machine does not inherit the whole account's provider cooldown. No scheduler
or background service was added; a permitted later verification resumes processing.

### Cache behavior

[router.py](../vendorguard/router.py) bumps extraction to `layout-5.0.schema-4` and
semantic prompt to `semantic-3.0`. Old history/cache rows are not overwritten or
deleted; new version/configuration keys prevent stale evidence reuse. Complete
cache hits still require schema/evidence validity and correct detected type.

New `partial_extraction_cache` stores source pages plus explicit incomplete document
metadata and validated facts. Later attempts validate retained facts against source,
re-scan candidate roles and request unresolved fields only, reusing text instead of
decoding the same PDF again. A partial-cache hit is not a complete-cache hit. Provider
errors may be retained as **technical retry metadata**, never as successful extraction.
Full current business checks always rerun; no decision or master lookup is cached.

Keys include bytes digest, expected slot, extraction/schema/prompt/aliases, semantic
provider/model/context/output settings and PDF limits. Execution pacing/prices do not
invalidate already validated facts. Enabling semantic processing or changing model/
prompt/limits still changes the key conservatively. Injected-client versus real-client
cache namespaces remain separate. Source/context retention is bounded by existing
PDF limits but adds local data volume; production retention/encryption is out of scope.

## Files and preserved application capabilities

Created: `vendorguard/evidence.py`, `vendorguard/document_ai.py`,
`vendorguard/execution.py`, `tests/test_architecture_v5.py`, this report and the policy
audit. Modified: `parser.py`, `aliases.json`, `semantic.py`, `router.py`, `schemas.py`,
`portal.py`, `workflow.py`, `.env.example`, and the existing semantic test helper.

The helper now accepts the remaining mandatory fields rather than assuming all six
are unresolved when a bank heading is deterministically recovered; it emits the new
strict document-response envelope. Its expected values remain test-only. The old
ambiguity regression now expects immediate conflict rather than delayed model rejection.
No original PDF fixture was changed, and no answer data entered runtime extraction.

M1–M4 workflow, idempotency, versioning, authorized retrieval, document-first review,
review queue, deterministic decisions/actions/messages, committed dashboard data,
transaction rollback and master screening remain exercised by the regression suite.
No policy/decision version increment was made because eligibility rules were unchanged.

## Development evaluation (not holdout performance)

The same now-development PDFs were rerun offline under a **new output directory**:
[development results](../benchmark_results/development-v5-offline-20261228/results.json).
No live or mocked model answers were supplied for this run.

| Measure | New offline development result |
|---|---:|
| Present facts correct | 82/185 (44.3%) |
| Including null/ambiguous annotations | 107/210 (51.0%) |
| Deterministic classification correct | 24/30 (80%) |
| Runtime-complete documents | 3/30 |
| Warm complete-cache hits | 3/30 |
| V10 ambiguous account | Withheld, explicit conflicting candidates |
| Conflicting PAN challenge | Withheld, explicit conflicting candidates |
| Actual LLM requests | 0 |
| Approved vendor master records | 0 |

These values are development feedback after observing/tuning against this corpus,
**not an independent generalization claim**. Broad extraction remains incomplete and
unchanged policies still conflict with expected approvals. No universal PDF-support
claim is warranted. Mandatory evidence never becomes optional to make a score improve.

## Proposed next live evaluation — requires new approval

Freeze this code/configuration and use a fresh unseen dataset for independent
generalization; optionally rerun this corpus explicitly as development comparison.
Use fresh cold and cache-only warm databases, the same date/policies/model, source
evidence/ambiguity metrics and separate controlled master-screening tests. Keep old
benchmark results intact. Capture sanitized per-attempt 429 headers so cause diagnosis
is possible; pace requests and honor deferred retry times rather than forcing completion.

With existing three-attempt/vendor cap, ten cold vendors and ten warm vendors permit
at most 30+30 attempts. Six challenges at two attempts each add at most 12: **72 total
attempts**, not the old 48 budget. At the previously documented $0.17/M input and
$0.36/M output rates, a planning allowance of 8,192 input and 1,800 output tokens per
attempt estimates **$0.14693**. Proposed future authorization: **$0.25 maximum planned
spend and 72 attempts**, with a provider/tokenizer preflight and current official price
verification before approval. Actual invoice may differ; unknown usage must remain
unknown. These are proposed limits, **not permission to run** and not measured costs.

Strict document replies may need more output than targeted calls; check truncation
and evidence validity before making cost/accuracy claims. Do not change models or
raise output limits silently. No LLM-only ablation is defined by this work.

## Remaining limitations

- Role/context/classification signals are heuristic and language/layout bounded.
- Dense/rotated tables, scans, mixed multi-document PDFs and unreadable characters
  may require review; no OCR/RAG/new framework.
- Document-level semantic JSON and new rate handling have mocked tests only, not a
  new live-provider validation. Model truncation and provider-specific header formats
  remain risks.
- True account-level daily quota coordination across multiple hosts is not implemented.
- Token/cost reservation is a conservative proxy, not a provider tokenizer or billing
  cap. End-to-end DB/UI processing is outside the extraction-stage time budget.
- Shared-code demo authentication, local synthetic SQLite storage and manual reviewer
  evidence references retain the previously documented production limitations.
- Material state/account/registration/date-policy changes await separate approval.

Actual final regression figures: [verification summary](architecture_v5_verification.md).
