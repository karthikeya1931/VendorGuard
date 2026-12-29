# Final evaluation plan and release-readiness checklist

Status: PREPARED, NOT LIVE-EXECUTED. Retain openai/gpt-oss-20b. Frozen production: semantic-3.3, layout-5.3.schema-7, decision-5.0. No extraction, alias, prompt, evidence validator or business-rule changes this phase. No deployment/push.

## Freeze and artifacts

[production_freeze.json](../benchmark_results/release-readiness-offline/production_freeze.json) records non-secret runtime, jurisdiction/alias configuration, revised-policy expectation, original dataset and fixture hashes. Check it before/after each evaluation; stop on drift. Do not hash/log .env contents. Preserve all historical result directories and original ground truth. New outputs must use fresh, non-overwriting directories named final-development-<run-id> and independent-holdout-<run-id>.

The development corpus is exactly **30 primary PDFs / 10 vendors + six robustness challenge PDFs**. It is not an independent holdout. Input-only metadata has been prepared separately in [development_inputs.json](../benchmark_results/release-readiness-offline/development_inputs.json), and all 30 paths, upload slots, signatures and fingerprints validated without executing extraction. Robustness challenges remain a separate evaluation cohort, never part of primary accuracy denominators.

The original [ground_truth.json](../benchmarks/vendorguard_holdout_dataset/ground_truth.json) stays unchanged. Decision-5.0 comparison uses [policy_adjusted_expectations_decision_5_0.json](../benchmarks/policy_adjusted_expectations_decision_5_0.json), alongside?not instead of?original expected outcomes. Reference date for final development evaluation: **2026-12-28**, matching revised expectations. Earlier model-comparison results used 2026-12-26 and are historical, not directly identical-date benchmark results.

## Three configurations and state

1. Optimized deterministic-only: current frozen deterministic parser and source/conflict validators; LLM disabled, hard zero-call/network guard. Separate fresh application and extraction database.
2. Optimized hybrid cold: current complete pipeline, 20B only, empty extraction/partial caches and fresh business database. Classification followed by extraction only when the frozen routing calls for it; isolated unresolved fields remain targeted. Actual source validation and decision-5.0 apply.
3. Optimized hybrid warm: initialize a *new* business database and copy only compatible extraction/partial-cache entries from the corresponding cold extraction store. Do not copy applications, approved vendor master, decisions, idempotency keys, notifications or review previews. Reprocess the same original PDFs and contacts in the same order; rerun every business/master rule against current warm-run state. Complete cache hits make no API calls. Partial entries may resume unresolved fields normally and incur new requests; those calls are measured, not hidden or forced to zero.

Use V01 before V09, fixed full vendor order, same reference date, hardware, environment and inputs across configurations. No seeded approvals. If V01 does not actually approve, the dependent V09 shared-account condition is NOT DEMONSTRATED; report both the raw decision agreement and dependency coverage. A separately labelled controlled screening test is not V09 end-to-end success.

Run document-first prepare/review/confirmed submission through the normal workflow. Evaluate the persisted final extraction snapshots, not an extra second extraction call that would contaminate cold latency/cache counts. Production may reuse review-stage extractions at submission; report those within-workflow cache hits separately from across-run warm-cache hits. Never count replayed decisions as a fresh benchmark decision.

Six robustness challenges: scanned/image-only, encrypted, incorrect type, missing mandatory information, conflicting PAN and invalid GSTIN checksum. For each, report source/readability/classification/extraction stage, prevention of approval, ambiguity/conflict handling, failed rules and vendor/human/system routing. Use isolated challenge workflows with clearly labelled companion-document setup; do not reward arbitrary selection from a true conflict. Invalid checksum is a business validation failure even when textual extraction is accurate. Unsupported scanned/encrypted PDFs must not be sent to the model without readable text.

## Metrics and denominators (preregistered)

Publish raw observations, per-field/per-document/per-vendor rows and aggregate tables for each configuration:

| Metric | Definition |
|---|---|
| Classification | Correct detected type / 30 primary documents; separately show unknown, ambiguous and wrong-slot classifications. Semantic evidence acceptance is separate from raw model labels. |
| Present-field exact extraction | Source raw_values string exactly equals expected printed_value, including case, punctuation and line breaks, over the same present-annotated fields in all configurations. Never compare canonical values while calling the result raw exact-match. |
| Canonical-normalized extraction | Existing deterministic canonicalization and existing field-specific business normalize function applied to actual and expected canonical_value; no newly learned synonyms. Invalid values do not match through two normalization failures. |
| Null and ambiguity | Expected-null fields scored separately; expected-ambiguous fields require unresolved value AND conflict/ambiguity detection, not accidental omission. Report TP/FP/FN and not-applicable when no examples exist. |
| Complete extraction | Report both production cacheable-complete documents / 30 and all-present-annotated-fields-correct documents / 30 (raw and normalized). The definitions can differ, particularly for optional fields. |
| Mandatory completeness | Grounded non-null mandatory fields / total required fields and documents with every mandatory field / 30. Explicitly missing/conflicting required evidence cannot count complete. |
| Decisions | Original-label agreement and revised-policy agreement separately / 10 vendors. Conditional dependencies separately disclosed. |
| False approvals | APPROVED despite revised expectation PENDING/REJECTED / all 10; also list each case. No technical or missing-evidence case may approve. |
| STP | First-pass APPROVED without human review or correction / all 10 unique applications. A technical failure stays in the denominator; separately report completion coverage. |
| Human review | Applications with persisted actual human-review-required issues / all 10. |
| Vendor correction | Applications with actual vendor corrective-action requests / all 10. Human review and correction can overlap; do not force rates to sum to 100%. |
| Reasons/actions | Persisted rule/reason sets and owner/action/reupload/human flags compared with explicit evaluator mappings. Report exact-set and required-code coverage separately. No substring matching or retroactive truth relabelling. |
| Latency | Median and nearest-rank P95 for primary documents and vendors separately; end-to-end includes parsing, pacing, retries, validation and committed persistence. Provider HTTP time separately. N=10 makes P95 essentially the maximum; do not imply a stable service SLO. |
| API/cost | Actual attempts including retries; successful responses/errors; input/output/reasoning tokens; model-specific estimated cost. Unknown usage remains unavailable. Reasoning counts are included in?not added to?completion totals. |
| Cache | Across-run validated complete hits / 30, partial-resume hits / 30 separately. Review-stage reuse separately. Calls avoided = matched cold calls minus warm calls for identical document work, reported signed if warm partial recovery costs more. Also show zero-call complete hits, never infer avoided calls from a hit percentage. |

Source-evidence acceptance, rejected/unsupported claims and incorrectly accepted conflicting identifiers get explicit counts. Do not conflate JSON-schema success with field correctness. Raw exact-match and normalized accuracy must appear side by side even if exact is lower.

Revised expectation file currently specifies required issue codes but does not fully specify every exact reason/action set. Before live execution, freeze a **separate evaluator-only mapping** for those missing action details using existing policy catalogue, original annotated actions and existing deterministic issue routing. Mark genuinely unspecified exact-set targets UNAVAILABLE rather than invent them. Runtime never reads this mapping. Policy-only results in benchmark_results/policy-5-0-only remain clearly labelled oracle business-rule tests, never PDF extraction/onboarding measurements.

## Independent holdout: five vendors / 15 PDFs

The new dataset is not present and has not been inspected. Support is prepared through [release_evaluation.py](../evaluation/release_evaluation.py), with tests in [test_release_evaluation.py](../tests/test_release_evaluation.py).

Required input-only inputs.json format:

```json
{"vendors":[{"vendor_id":"H01","processing_order":1,"contact":{"contact_person":"Synthetic Contact","email":"contact@example.test","phone_number":"9000010101","product_category":"Synthetic services","correspondence_address":"Optional"},"documents":[{"document_id":"H01-GST","document_type":"gst_certificate","path":"vendors/H01/gst.pdf","sha256":"<actual PDF hash>"}]}]}
```

Each vendor must provide exactly GST/PAN/BANK upload slots (the abbreviated example shows only GST). Five vendors and 15 unique document IDs are enforced. The loader rejects path escape, bad signatures/hashes, duplicate IDs/order/slots and answer-bearing extra properties; it reads only inputs.json and PDFs, **never ground_truth.json**. A test deliberately supplies invalid ground-truth JSON and verifies ingestion still succeeds. Inputs may be supplied as a separate file outside the PDF folder, avoiding modifications to original datasets.

Before extraction, a separate ingestion/evaluation preparation process verifies counts, readability/page geometry, fingerprints and expected schema; it exports only contacts, ordering, upload slots and PDF bytes. Production extraction runs from that package in a separate process with no oracle objects in scope. Post-run scorer joins ground truth to persisted immutable results. The provided loader/scoring helpers establish the boundary; the complete final live orchestration/report exporter remains an execution step after approval, not a claim that every final metric has already been produced.

The holdout evaluator uses the same frozen runtime and all three configurations where budget permits. Its ground truth must explicitly document revised-policy scope and dependent scenarios. Do not adapt aliases/prompts/validators or change expected answers after results. Conventional, unfamiliar, narrative, multipage and authoritative-conflict cases remain in the denominator even when unsupported. Any unsupported annotation is reported, not coerced into a supported field. No model sees target values.

## Live request, expenditure and time plan ? approval required

20B only, standard documented rates $0.17/M input and $0.36/M output. Frozen caps: targeted output 1,800, classification at most 900, document extraction 2,400, input context 8,000 characters. Account-specific headers must be checked on approved execution. Public and previously observed limits: 10 RPM, 100 RPD, 8,000 TPM, 200,000 TPD; actual organization values prevail. Request/reset headers refer to DAILY request counts, not RPM. Pricing/limits rechecked at planning time: [model pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b), [rate limits](https://console.groq.com/docs/rate-limits).

### Theoretical exhaustive ceiling

There are 51 PDF inputs (36 development including robustness + 15 independent). A readable uncertain document can need one classification and one extraction request, each with at most one eligible transient retry: at most **four attempts per cold document**. For pessimistic budgeting, an incomplete partial-cache warm document can need the same four again. Deterministic, encrypted, scanned, conflicting and complete-cached cases generally need fewer or zero.

| Phase | Maximum paid attempts |
|---|---:|
| Development hybrid cold, 36 PDFs | 144 |
| Development hybrid warm, 36 PDFs | 144 |
| Independent hybrid cold, 15 PDFs | 60 |
| Independent hybrid warm, 15 PDFs | 60 |
| Deterministic-only passes | 0 |
| Total exhaustive ceiling | **408** |

The four-attempt allowance is shared across review/confirmation re-entry for the same document within that phase: duplicate or partial recovery requests are not an extra hidden allowance. If the normal workflow needs additional unresolved work beyond that allowance, record it as budget-limited and do not claim exhaustive completion. This is a bounded planning envelope, not a guarantee that every model response will become complete.

Add at most two model-availability/configuration preflight HTTP checks: **410 total HTTP attempts maximum**. Warm document extraction might be complete and require zero calls; its zero is a measured result, not a budgeting assumption. Classification is never retried merely because evidence failed; only bounded eligible provider/transport failures qualify.

Conservative spend envelope for a request body capped at 16,000 UTF-8 bytes plus 256 planning tokens and 2,400 output tokens: (16,256 ? .17 + 2,400 ? .36)/1M = **$0.00362752/attempt**. Exhaustive 408-attempt envelope = **$1.48002816**, so propose **$1.50 estimated maximum** if an exhaustive worst-case authorization is desired. Oversized payloads are deferred/reported instead of silently truncating frozen evidence context. This proxy is not actual token consumption; actual returned usage/cost is reported separately, failed-call billing can be unavailable.

At 100 RPD, the exhaustive ceiling requires **at least five daily quota windows**, potentially more with existing account usage. It is not a responsible same-day promise and can conflict with the January 1 deadline. Conservative token-reservation pacing at the planning maximum could take up to roughly 16 active hours across those windows. The historical observed payloads were much smaller; this is a safety ceiling, not a forecast.

### Recommended deadline-first authorization

Propose an initial global cap of **96 paid attempts / $0.35 estimated**, plus at most two preflight checks (**98 HTTP attempts total**), preserving the same frozen runtime and measurement rules. Allocate up to 60 to development cold + robustness, reserve 24 for independent cold, and 12 for warm unresolved work; complete warm hits do not spend attempts. Retries are inside?not additional to?each allocation. Never consume the holdout reserve for ad hoc development tuning. If the independent set has not arrived, preserve that allocation rather than manufacture a substitute.

Planning forecast, not measured: around **40?96 paid calls, 30?120 minutes active execution** if current daily quota is sufficient. Remaining quota and long provider reset delays may force a pause into a later window. Recheck counters before each batch; do not repeatedly retry an exhausted daily quota. At the conservative envelope, 96 attempts reserve $0.34824192, within $0.35.

All PDFs can still be processed through the application when a live budget is exhausted, but unresolved semantic work must be labelled **BUDGET_LIMITED / NOT_COMPLETED**, not silently presented as measured parser failure or successfully completed final benchmark. Report a coverage matrix and untouched/unattempted fields explicitly. If the initial allocation cannot complete all three configurations, the report is provisional; do not call it the final exhaustive result. Additional authorization can resume frozen partial evidence without changing prompts or expectations.

Shared ledger persists across phases, restarts and processes: count requests BEFORE transport, reserve conservative spend BEFORE transport, retain errors/usage and avoid replaying successful work. Pacing is sequential, at least six seconds apart with rolling token accounting and actual Retry-After/reset headers. Stop repeated provider schema failures, exhausted daily quota or unproductive persistent errors. No model substitution or concurrency. Never use old evaluator hardcoded 48-call/$0.15 authorization as the new release budget.

## Release-readiness checklist and evidence

| Scenario/control | Evidence and current status |
|---|---|
| A1 deterministic APPROVED | Offline ordered workflow test confirms approval and zero model calls; prior actual deterministic onboarding also passed. |
| B1 AI-assisted APPROVED | Offline controlled-provider regression passes. Separately, prior controlled live model comparison genuinely committed one APPROVED record with 20B and verified complete bank cache reuse. That historical live result is not a new release benchmark or repeatability guarantee. |
| C1 incorrect submission | Ordered workflow test returns PENDING with PAN mismatch/correction request. This fixture is a wrong PAN identity, not necessarily a wrong PDF classification. |
| C2 corrected resubmission | Same application, version 2, new run; unchanged GST/bank extraction reused, corrected PAN re-extracted; exactly one eventual approved master record. |
| D1 shared bank review | Ordered tests require PENDING / HIGH_RISK_MANUAL_REVIEW after A1 exists, no disclosure of another vendor's identity. Separate missing-dependency test remains covered. |
| Fictional prohibited vendor | Rejection and precedence tests pass; registry is synthetic demonstration only. |
| Retrieval/authentication | Resume-token binding, invalid/unauthorized access, internal recovery and preview binding tests covered. No unrestricted ID search. |
| Dashboard/history | Persisted metric denominators, telemetry, gated dashboard, version/notification history and Streamlit AppTests covered. |
| Commit/rollback/idempotency | Ordered tests assert three approved master records across five fixture cases, immutable evidence, unique versions/runs, atomic rollback, concurrent screening and duplicate-click handling. |
| Communications | Notification persistence/history covered; email disabled in evaluation, no claim that a message was delivered. |
| Dataset/evidence safety | Fixture verifier, current source-grounding/conflict/readability tests and unchanged fingerprints required. |
| Demo/release gate | Manual browser smoke test and final live benchmark still pending; offline tests are not a new manual/UI or live model run. No deploy/push authorized. |

Relevant tests: test_m3.py::test_ordered, test_rejected_and_precedence, test_idempotency, test_rollback_and_sanitized_audit and concurrency tests; test_m2.py::test_b1_and_recheck; test_m4.py::test_resume_authorization, test_pending_correction, test_dashboard_denominators_and_telemetry, test_b1_preview_reuse and UI tests. Frozen source/evidence tests remain in the full suite.

Final manual demonstration after approval: launch normal Streamlit app; new A1 approval and copy application reference; B1 review/confirm showing real extraction telemetry; C1 then authenticated C2 correction replacing PAN only; D1 human review after A1; separate fictional prohibited fixture rejection; authorized retrieval, dashboard, and persisted notification history. Use a clean demo DB and never treat notification accessibility as email delivery.

## Deliverables and stop point

Prepared evaluation-only input loader, raw/canonical scorer, freeze manifest, input package and regression tests; no production edits. Future execution will emit benchmark_summary.csv, document_results.csv, field_results.csv, vendor_decision_results.csv, robustness_results.csv, API/cache telemetry and benchmark_report.md, preserving original/revised expectations in distinct columns. Policy-only oracle results remain a separate section.

No new live API calls were made. No new independent dataset or its answers were inspected. Final offline run: **342 passed, 5 preexisting warnings, 58.69 seconds, 93% production statement coverage**; Ruff passed. All 36 development PDF signatures/hashes verified; 22 original benchmark artifacts unchanged; production/data freeze intact and configured model confirmed as openai/gpt-oss-20b. Full offline verification results are in [pytest.txt](../benchmark_results/release-readiness-offline/pytest.txt). The project remains an evidence-gated prototype, not certified universal PDF extraction or production readiness. Stop here for budget/execution review.
