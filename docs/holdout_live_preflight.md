# Holdout comparison: live preflight (no inference executed)

## Frozen baseline and scope

Preserve `benchmark_results/holdout-offline-20261228/` unchanged. Production baseline
is commit `3c2ade5`, extraction `layout-4.3.schema-3`, policy `decision-4.2`, reference
date 2026-12-28. No parser, aliases, production prompts, routing, business rules or
ground-truth changes are authorized by this comparison.

Run existing hybrid cold-cache, existing hybrid warm-cache and the six separate
robustness challenges only after explicit live-budget approval. No model substitution
if configured model fails. Record errors rather than silently changing JSON mode,
classification or fallback eligibility.

The requested comparison table will retain deterministic-only, LLM-only, hybrid cold
and hybrid warm rows. **LLM-only is not an existing defined configuration**: sections
A/B specify only deterministic and existing hybrid. Until a separate model-only
extraction protocol is approved, its row must say NOT RUN / undefined, not fabricate
results or silently invent an architecture/prompt.

## Observed local configuration (secrets omitted)

- Provider: Groq. Model: `openai/gpt-oss-20b`.
- Local `LLM_ENABLED=false`; benchmark process alone will explicitly enable it after
  approval. A credential is present; neither its value nor environment file is exported.
- Timeout: 12 seconds per attempt. Maximum one eligible retry.
- Existing per-submission budget: 3 attempts total, including retries.
- Context selection limit: 8,000 characters. Output limit: 1,800 completion tokens.
- Existing strict JSON-schema response and source-evidence validation unchanged.

Official documentation lists the model and JSON-schema capability:
https://console.groq.com/docs/model/openai/gpt-oss-20b
https://console.groq.com/docs/structured-outputs
Account-specific access has not been tested with an inference request.

## Offline payload preflight

An observer captured payloads immediately before the provider call, then aborted
without returning fabricated model answers. This is request planning, **not a model
benchmark**. Existing parser and eligibility gates were used unchanged.

| Vendor | Currently eligible primary PDFs | Maximum attempts with existing 3-attempt submission cap |
|---|---:|---:|
| V01 | 2 | 3 |
| V02 | 0 | 0 |
| V03 | 1 | 2 |
| V04 | 1 | 2 |
| V05 | 1 | 2 |
| V06 | 1 | 2 |
| V07 | 2 | 3 |
| V08 | 1 | 2 |
| V09 | 1 | 2 |
| V10 | 3 | 3 |
| Total | 13 | 21 |

Three challenges currently reach fallback: incomplete bank, invalid GSTIN and
conflicting PAN. Maximum two attempts each = six. Scanned, encrypted and unknown
purchase-order inputs do not reach the model. Unknown primary classification also
prevents model fallback; enabling Groq cannot repair that path in this experiment.

Budget for the whole comparison:

- Cold primary: at most **21 attempts**.
- Warm primary: conservatively at most **21 attempts**. Only successfully validated
  complete extractions are cached; warm does not guarantee zero additional calls.
- Six robustness documents: at most **6 attempts** for existing eligibility.
- **Aggregate hard request cap: 48**, no requests beyond the cap, no automatic
  benchmark restarts or provider substitution. Stop on authentication/model-access
  configuration failure instead of repeatedly attempting the rest of the dataset.
- No separate billable smoke test is necessary; first actual eligible request is
  part of the budget. Retried requests count against both global and local limits.

## Pricing and estimates

Official model page checked for this preflight lists standard synchronous USD rates:
**$0.17 / million input tokens; $0.36 / million output tokens**. No batch/cached-input
discount is assumed. Local extraction-cache hits make no provider request; they are
not the same thing as provider prompt caching.

Observed serialized payload sizes: 1,770–2,332 UTF-8 bytes including request metadata
and response schema. A bytes/4 heuristic suggests about 442–583 tokens per payload,
but this is **not model tokenization** and server/schema/reasoning accounting may differ.

For approval planning, reserve 8,192 input tokens per attempt plus the existing
1,800-token completion cap:

- 48 attempts × 8,192 input = **393,216 estimated input-token allowance**.
- 48 attempts × 1,800 output = **86,400 maximum requested completion tokens**.
- Estimated allowance cost: 393,216 × 0.17 / 1M + 86,400 × 0.36 / 1M
  = **$0.09795**, approximately **$0.10**.

This is a conservative planning estimate, **not a guaranteed invoice ceiling**:
input tokens have not been measured by the provider and failed requests may lack
usage. Proposed spend authorization is **up to $0.15** with the 48-request cap.
Meter every returned usage record and stop if the observed spend plus conservative
next-request allowance would exceed authorization. Record missing usage as unknown;
do not present a partial usage sum as the complete bill. No real consumption or
cost has yet been measured for these live configurations.

## Fair runtime and reporting design

- Reuse the original scorer, field mapping and 210-field denominator, including
  the separate 185-present-field result and explicit ambiguous-field penalty.
- Same 30 primary PDFs, unchanged fingerprints and contact inputs, V01→V10 order,
  reference date and business policies. Freeze process/model settings for cold/warm.
- New databases per configuration. Warm database may receive **extraction-cache
  entries only** from cold, never vendor-master or application rows. Rerun every
  current business check; never replay cached decisions.
- Per-request wrapper records latency, attempts/retries and usage from actual Groq
  responses while preserving the current payload and error behavior. Original
  document telemetry alone can lose per-attempt usage, so aggregate the wrapper's
  real response records rather than inventing retry token consumption.
- Classify failure stages from observed fields/errors/strategies; identify uncertain
  diagnoses as such. An invalid-source-value marker alone does not prove a spatial
  rather than normalization cause.
- Report both error-free runtime extraction and scoring-complete extraction; they
  are not interchangeable. Report classification, extraction, decisions, reason sets
  and resolution actions separately. A matching PENDING status with the wrong reason
  is not scenario success.
- P95 uses the explicitly documented nearest-rank method, with sample size. Account
  for provider timeouts and wall-clock processing rather than substituting estimates.
- Robustness gets isolated workflows with fixed valid companion documents, separate
  from primary denominators. Check underlying rule/action as well as no approval;
  unrelated failures must not conceal a selected conflicting value.
- Independently controlled shared-bank screening is labeled a component test, not
  evidence that V09 succeeded. Never seed an approved vendor in primary workflows.

## Exact policy incompatibilities (counterfactual, not measured hybrid failures)

| Vendor | Expected | Rule ID / immutable source evidence |
|---|---|---|
| V01 | APPROVED | `GSTIN`: prefix 33, not permitted 36 |
| V02 | APPROVED | `GSTIN`: prefix 27; `account_type`: CASH_CREDIT, required current |
| V03 | APPROVED | `GSTIN`: prefix 19 |
| V04 | APPROVED | `GSTIN`: prefix 08 |
| V05 | APPROVED | `GSTIN`: prefix 29 |
| V06 | APPROVED | `GSTIN`: prefix 23; `account_type`: OVERDRAFT; `REGISTRATION`: CASUAL_TAXABLE_PERSON; `issue_date`: 2023-03-22 before `valid_from` 2023-04-01 |
| V07 | APPROVED | `GSTIN`: prefix 30 |

These source values are annotated in the frozen ground truth and visible in the
PDFs. Current rules require Telangana GST, current account, regular registration
and issue-date chronology. Some were not reached with usable values in the offline
run: distinguish policy counterfactuals from actually recorded failed rules.
V08/V10 are also outside state scope. V09 has state 36, but if V01 is not approved,
mark its dependent banking scenario NOT DEMONSTRATED, irrespective of PENDING status.

## Planned final deliverables

`benchmark_summary.csv`, `document_results.csv`, `field_results.csv`,
`vendor_decision_results.csv`, `robustness_results.csv`, `benchmark_report.md`.
Do not mark pending-live rows as measured zeroes. Leave usage/cost unavailable when
the provider does not return it. Original baseline JSON/report remain untouched.

Live comparison is awaiting the user's explicit budget approval. No production
improvement, tuning, new model-only prompt or paid inference has been executed.
