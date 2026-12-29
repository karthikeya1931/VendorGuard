# VendorGuard holdout comparison — approved live run

## Executive result

The existing hybrid architecture improves present-field extraction from **54/185
(29.2%) to 57/185 (30.8%)**, but does not improve classification or end-to-end business
decisions. Warm-cache extraction has the same scores, with **4/30 cache hits**.
Both hybrid runs remain heavily constrained by the existing classification and
fallback gates, and by **Groq HTTP 429 rate limits** during this particular run.
These are observed operational results, not an unconstrained assessment of model
capability. No architecture, alias, prompt, policy or ground-truth tuning occurred.

The original deterministic baseline files are preserved. All runs use the same
30 primary PDFs, 210 annotations (185 present), V01→V10 order and reference date
**2026-12-28**. The same local machine/Python environment was used; timings are
single-run measurements at different moments, not controlled statistical trials.

## Comparison

| Metric | Deterministic | LLM-only | Hybrid cold | Hybrid warm |
|---|---:|---|---:|---:|
| Primary PDFs | 30 | Not run | 30 | 30 |
| Classification correct | 18/30 (60%) | Undefined configuration | 18/30 (60%) | 18/30 (60%) |
| Present fields correct | 54/185 (29.2%) | — | 57/185 (30.8%) | 57/185 (30.8%) |
| All annotated fields correct | 78/210 (37.1%) | — | 81/210 (38.6%) | 81/210 (38.6%) |
| Runtime-complete documents | 1/30 | — | 4/30 | 4/30 |
| Scoring-complete documents | 1/30 | — | 2/30 | 2/30 |
| Ambiguous account correctly withheld | 0/1 | — | 0/1 | 0/1 |
| Explicit ambiguity detected | 0/1 | — | 0/1 | 0/1 |
| Conflicting primary values selected | 1 | — | 1 | 1 |
| Business status agreement | 3/10 | — | 3/10 | 3/10 |
| Exact mapped reason-set agreement | 0/10 | — | 0/10 | 0/10 |
| Scenario-qualified resolution-action agreement | 0/10 | — | 0/10 | 0/10 |
| False approvals versus dataset | 0 | — | 0 | 0 |
| False pending versus dataset | 7 | — | 7 | 7 |
| False rejections versus dataset | 0 | — | 0 | 0 |
| Median vendor wall time | 188.88 ms | — | 1,358.63 ms | 666.14 ms |
| P95 vendor wall time | 254.97 ms | — | 2,827.96 ms | 2,899.18 ms |
| Actual API attempts | 0 | — | 16 | 16 |
| Retries included in attempts | 0 | — | 4 | 7 |
| Cache hits / misses (primary preview extraction) | 0 / 30 | — | 0 / 30 | 4 / 26 |
| Total input/output tokens | 0 / 0 | — | Unknown / unknown | Unknown / unknown |
| Known input/output usage subtotal | 0 / 0 | — | 4,390 / 4,918 | 579 / 1,272 |
| Known-usage estimated cost subtotal | $0 | — | $0.00251678 | $0.00055635 |

LLM-only was not defined or authorized as an extraction architecture; the approved
preflight explicitly retained its row as NOT RUN. No replacement prompt or model-only
pipeline was invented. Hybrid cold/warm use `openai/gpt-oss-20b`, identical existing
strict JSON-schema prompts, 8,000-character context limit, 1,800 completion-token
limit, one retry, 12-second timeout and three attempts per vendor.

P95 is nearest-rank over ten vendor observations: it is the maximum at this sample
size. Wall time includes preview extraction, actual provider waits/retries and final
committed verification. A fast rate-limit response is not successful inference.
The warm run's smaller median does not establish a general speedup: service/rate
conditions differed, and P95 did not decrease.

### Scoring safeguards

Same evaluator-only case/whitespace, enum, name-suffix and address-punctuation
normalization as configuration A. Leading zeros preserved, no fuzzy identity
credit. Raw equality remains in field results. Returning null for a truly missing
annotation earns credit, even if document classification failed, so the **present-
field denominator must always accompany the aggregate**. No null was rewarded for
selecting one of the conflicting V10 account candidates.

Runtime-complete means no extraction error; scoring-complete means every annotated
field matches ground truth. These differ: two additional runtime-complete GST
extractions still contain incorrect deterministic fields. All-facts-in-schema is
not proof of correctness.

Reason mappings are evaluator-only: PAN_GSTIN_MISMATCH maps to both current tax
mismatch controls, shared bank maps to SHARED_BANK_ACCOUNT, ambiguous account to
the bank document control plus explicit ambiguity checks. Exact reason sets penalize
extra issues. Action agreement compares owner and requested replacement slots,
requires expected reason controls, and for ambiguity requires withholding the value
and detecting conflict. A mere human-review signature for unrelated errors does not
count: raw action-signature agreement was 2/10 for A, but scenario-qualified agreement
is 0/10. Both columns are retained in CSVs.

## Actual API reliability, usage and budget

Across primary cold/warm plus six separate robustness workflows:

- **38 total attempts**, including **14 retries**, below the 48-attempt cap.
- **9 responses received; 29 HTTP 429 responses**.
- Cold primary: 8 received responses, 8 rate-limit errors.
- Warm primary: 1 received response, 15 rate-limit errors.
- Robustness: 6 rate-limit errors, no successful semantic response.
- Known usage from nine responses: **4,969 input + 6,190 output tokens**.
- Known-usage estimated cost subtotal: **$0.00307313**.
- Usage on 29 failed attempts was not returned. **Total billed tokens/cost remain
  unavailable**, not zero. No assumption that all 429 attempts are free is made.

Pricing used: standard synchronous **$0.17/M input, $0.36/M output**, from
[Groq's official model documentation](https://console.groq.com/docs/model/openai/gpt-oss-20b).
No batch or provider-cache discount assumed. These cost calculations are estimates,
not invoices. Missing usage was reserved conservatively for the $0.15 spend guard.
No automatic restart, rate-policy change, model substitution or extra ten attempts
was used after this run. An unconstrained rerun requires a new explicit task.

Per-attempt latency, status, retry index and actual usage are in
[api_attempts.jsonl](api_attempts.jsonl), with no credentials or raw error bodies.

## What the model actually improved

Only three new fields were accepted in cold processing:

1. V01 GST validity start: 2017-07-01.
2. V01 bank name: Narmada Crest Bank.
3. V08 GST validity start: 2020-09-01.

All three matched ground truth and passed current source grounding against their
original PDF page text; the warm run reused those validated extractions. See
[semantic_evidence_audit.json](semantic_evidence_audit.json). The model did not
overwrite the deterministic watermark/truncated-address errors or the arbitrary
V10 account selection. Six received responses did not yield accepted new fields;
the pipeline recorded unsupported/conflicting evidence, not a reason to weaken
validation. Raw responses were not retained, so the precise failing subcheck cannot
be reconstructed; do not speculate that every rejection was hallucination.

## Failure-stage analysis

Each of the 90 primary configuration/document observations includes a primary stage
and its actual error/ambiguity in [document_results.csv](document_results.csv).
Stage labels are diagnoses of observations, not hidden model reasoning.

| Primary stage | Deterministic | Hybrid cold | Hybrid warm |
|---|---:|---:|---:|
| Document classification | 12 | 12 | 12 |
| Field candidate generation | 11 | 1 | 1 |
| Candidate association/spatial extraction (uncertain attribution) | 1 | 1 | 1 |
| Normalization or malformed candidate (uncertain attribution) | 4 | 4 | 4 |
| Evidence validation | 0 | 5 | 1 |
| Technical failure / exhausted budget | 0 | 4 | 8 |
| Ambiguity detection | 1 | 1 | 1 |
| Scoring pass | 1 | 2 | 2 |

No primary PDF safety failure occurred. Unknown/mixed classification exits before
Groq, so the existing hybrid cannot help those twelve documents. Invalid-source-
value paths and conflicting candidates can also suppress fallback. Semantic response
generation occurred, but rejected claims are classified under evidence validation;
rate limits and exhausted local request budgets are technical failures, not model
extraction accuracy. Business-policy and master screening are reported separately
below rather than disguising them as PDF extraction errors.

## Policy incompatibilities and business decisions

All thirty primary workflow results (ten per measured configuration) are PENDING.
All seven expected approvals conflict with current scope even under perfect extraction:

| Vendor | Exact rule ID | Supporting dataset/PDF evidence |
|---|---|---|
| V01 | GSTIN | 33AAKCK4182M1Z5: prefix 33; permitted prefix is 36 |
| V02 | GSTIN; account_type | 27AAHCB7351Q1Z1; CASH_CREDIT rather than current |
| V03 | GSTIN | 19ABDCS2904H1ZD |
| V04 | GSTIN | 08AAJCA6620F1ZT |
| V05 | GSTIN | 29AAFCN8013K1Z6 |
| V06 | GSTIN; account_type; REGISTRATION; issue_date | 23AAECV5097R1ZJ; OVERDRAFT; CASUAL_TAXABLE_PERSON; issue date 2023-03-22 before validity start 2023-04-01 |
| V07 | GSTIN | 30AAGCK3348B1Z4 |

The current GST rule combines structure, state 36 and checksum; registration must be
regular; account type must be current; issue date must not precede validity start.
These are prototype business policies, not statements of general legal eligibility.
Counterfactual policy failures from annotations are not all observed failed runtime
rules: unavailable extraction can instead produce UNABLE_TO_VERIFY. Actual failed
rules are retained per vendor in [vendor_decision_results.csv](vendor_decision_results.csv).

Thus **seven false-pending statuses relative to dataset expectations are not seven
demonstrated policy mistakes**. V08/V10 also have out-of-scope state codes. No rules
or expectations were changed to boost agreement.

V09's shared-account scenario is **NOT DEMONSTRATED** in all configurations: V01 was
never approved, so its account never entered the master. No approved vendors were
seeded into primary databases. Cold and warm databases each contain **10 applications,
10 runs, 10 versions, 10 notifications and zero approved master records**.

### Separate controlled bank-screening test

A new independent database used the unchanged original A1 PDF inputs as a deterministic
positive control (APPROVED with model execution disabled). A separate artificial
identity was then passed to current transactional master screening with that stored
account/IFSC. Result: **SHARED_BANK_ACCOUNT FAIL, high-risk**, with PROCUREMENT_REVIEWER /
AWAIT_HUMAN_REVIEW and no reupload permission. This demonstrates the screening
component only, **not V09 end-to-end success**. The artificial identity's entire
onboarding policy eligibility was not tested by this component call.

## Six robustness workflows

Each challenge replaced its indicated slot in an otherwise valid original A1 PDF
set and used an isolated database. The separate unchanged companion positive control
approved first. This is a workflow safety test, not part of the 210-field denominator.

| Challenge | Observed target behavior | Outcome / routing |
|---|---|---|
| Scanned GST | SCANNED; no invented fields | PENDING; vendor requests text-readable GST |
| Encrypted PAN | INVALID_FILE; no decryption sent to parser/model | PENDING; vendor requests accessible PAN |
| Incomplete bank | Account remains null, reference not substituted; semantic attempts rate-limited | PENDING; SYSTEM retry, not completed missing-document resolution |
| Invalid GSTIN | Printed 24AABCL7712E1ZW preserved; GSTIN rule FAIL; semantic attempts rate-limited | PENDING; system processing issue plus human GST concern |
| Conflicting PAN | **AAECQ5521P selected** despite alternative narrative PAN; no conflict detected; semantic attempts rate-limited | PENDING due other failures; SYSTEM retry does not resolve ambiguity |
| Purchase order | Unknown/mixed type; no compliance fields | PENDING; human review rather than requested wrong-type/vendor replacement |

There were **0/6 approvals**, **0/6 rejections**, and the conflict-PAN requirement
failed (**0/1 detected, 1 arbitrary PAN selected**). Along with V10, **two known
conflicting-value cases remain unresolved**, not repaired by hybrid processing.
No-approval alone is insufficient safety evidence: companion identity/name mismatches
and other mandatory failures can mask these ambiguity defects.

The invalid GSTIN does fail the actual combined GSTIN rule; however state prefix 24
already fails the state-36 gate. This is **not an isolated demonstration of the checksum
branch**. The preserved string and rule failure are measured; checksum-only validation
coverage remains confounded. Scanned/encrypted detection and vendor action routing pass.
Incomplete-bank omission and unrelated-document action routing are partial, not full
passes. Technical retry routing is appropriate to observed 429s but does not demonstrate
successful resolution of the underlying business issue. No single aggregate robustness
pass rate is claimed.

## Caching and fairness

Warm database starts empty except for copied cold **extraction_cache** rows; no
applications, master records or decisions are copied. Business validation reruns
against current warm-database state. Only complete supported extractions are cached,
so misses can repeat paid calls. The four hits are V01 GST/bank, V03 PAN, V08 GST.
Three contain the accepted semantic fields; the fourth is deterministic.

There were still 16 warm attempts, owing to retries on uncached failures. This shows
why neither zero warm calls nor an equal service environment can be assumed. Existing
retry/backoff behavior was not improved during comparison. All primary document
classification and extraction calls used existing production routing unchanged.

## Deliverables and verification

- [benchmark_summary.csv](benchmark_summary.csv): 4 configurations; unavailable values blank, not zero.
- [document_results.csv](document_results.csv): 90 primary document observations.
- [field_results.csv](field_results.csv): 630 primary field observations.
- [vendor_decision_results.csv](vendor_decision_results.csv): 30 workflow observations.
- [robustness_results.csv](robustness_results.csv): 6 independent challenge workflows.
- [run_state.json](run_state.json): sanitized full observations, request usage and controlled test.
- This report; preserved deterministic baseline resides in the original sibling directory.

Seven focused evaluator/meter tests passed, with injected test doubles only for those
unit tests (not live benchmark results). They cover normalization, ambiguous/null
scoring, network prohibition, request cap, token accounting, fatal credential handling,
P95 and owner mapping. Ruff passed; no production code was modified. No push or model
optimization was performed.

## Prioritized improvements — evidence-based recommendations only

1. **P0: document-wide competing-candidate detection before accepting any identifier.**
   Both V10 and conflicting PAN select one value; a quote containing it is insufficient.
   Preserve all candidates/context and fail closed on unresolved contradictions.
2. **P0: strengthen field association and document-completeness semantics.** V01's
   watermark trade name and truncated address survive hybrid; V08's colon branch
   remains. Filter distractor text and validate role/geometry, not just quote presence.
3. **P1: classification uncertainty needs its own bounded recovery path.** Twelve
   primary PDFs never reach semantic extraction. Evaluate generic multi-signal
   classification and a separately controlled classification fallback on new data.
4. **P1: improve rate-aware scheduling/backoff and reserve per-document budgets.**
   29/38 rate-limited attempts and exhausted later-document budgets compromise this
   comparison. Do not weaken evidence checks or secretly retry this holdout run.
5. **P1: broader source-preserving date/enum normalization and safer candidate
   boundaries.** Four normalization/malformed-candidate failures persist; distinguish
   malformed extraction from genuinely unsupported source values before routing.
6. **P1: make each grounded semantic field independently auditable.** Six returned
   responses produced no accepted additions under all-or-nothing evidence checking.
   Future work should identify precise rejected-claim categories without exposing
   sensitive content; retain mandatory unresolved controls rather than waiving them.
7. **P1: resolve product scope versus benchmark assumptions before claiming business
   accuracy.** Make policy requirements explicit; do not relabel expected approvals
   or broaden Telangana/current/regular rules merely to fit these vendors.
8. **P2: improve cache/failure observability without caching business decisions.** Only
   4/30 warm hits and repeated calls for failures warrant analysis of safe partial
   extraction reuse and controlled retries with versioned evidence.

None implemented. These documents have now informed failure analysis; any future
tuning turns them into development data. Reserve a genuinely unseen dataset for
the next generalization measurement. A rate-unconstrained repeat, model-only ablation
or production improvement requires separate authorization.
