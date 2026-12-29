# Controlled live model comparison

## Scope and integrity

Approved models: openai/gpt-oss-20b and openai/gpt-oss-120b. Frozen semantic-3.3 / layout-5.3.schema-7, decision-5.0. No production code, prompts, aliases, validators, policies, model configuration file or ground truth changed during execution. No deployment or push. These are development cases, not independent holdout results.

Authenticated GET /models confirmed both IDs were available to this account before inference. Initial GET returned HTTP 403 using urllib's default user agent; a second GET using the same VendorGuard user agent as the existing inference adapter succeeded. The different user agent is associated with the result; the exact provider/WAF cause is unconfirmed. Both checks were counted against the authorization: **2 availability attempts + 8 inference attempts = 10 total API attempts**, below 16. Zero inference retries/errors. No further calls are planned.

All four paired requests were byte-equivalent after removing the model ID: source text, context, prompts, structured schemas, caps and reasoning settings identical. Proof is in identical_input_checks.json. Frozen runtime hashes verified unchanged at completion. All 22 original benchmark fingerprints remain unchanged. Original artifacts were not overwritten. Separate gpt-oss-20b.db and gpt-oss-120b.db prevented cross-model cache sharing. No model saw another model's output or expected extracted answers. Fixture form inputs were used only as ordinary applicant data for the actual B1 workflow, never as extraction/model context. Scoring read ground truth only after extraction.

## Measured comparison

| Metric | 20B | 120B |
|---|---:|---:|
| V05 accepted correct classification | 0/1 | 1/1 |
| Correct present fields, fixed existing evaluator | 11/15 (73.3%) | 10/15 (66.7%) |
| B1 mandatory grounded fields | 6/6 | 5/6 |
| V03 mandatory grounded fields | 4/6 | 4/6 |
| Complete bank documents (B1 and V03) | 1/2 | 0/2 |
| V04 targeted bank_name | 1/1 | 1/1 |
| Accepted non-null semantic field claims | 9/11 | 8/11 |
| Rejected non-null semantic field claims | 2/11 | 3/11 |
| Additional incomplete accepted noncritical field | 0 | 1 (V03 branch) |
| Inference attempts / retries / errors | 4 / 0 / 0 | 4 / 0 / 0 |
| Input tokens | 2,715 | 2,715 |
| Output tokens | 559 | 1,189 |
| Reported reasoning tokens (included in output) | 68 | 401 |
| Median HTTP provider round trip | 641.23 ms | 809.17 ms |
| Estimated API usage cost | $0.00066279 | $0.00174014 |

Total measured usage cost estimate **$0.00240293**; conservative pre-request reservations **$0.01406732**, below $0.10. Rates used: 20B $0.17/M input, $0.36/M output; 120B $0.33/M input, $0.71/M output. No cached-input pricing discount assumed. Availability checks have no completion-token usage. These estimates are not provider billing invoices.

### Denominators and normalization

The 15 present fields comprise seven B1 bank fields, seven V03 bank fields and one requested V04 field. V05 was a classification-only task and is excluded from extraction denominators. Complete-document denominator is two (B1, V03), not all four tasks; targeted extraction is not full-document extraction. B1/V03 required six fields each. Completeness reflects the production evidence/schema contract, not matching every optional ground-truth annotation.

The original evaluator deliberately remains unchanged. Both models returned **Current Account** on V03; 20B returned **current account** on B1. The existing business normalizer recognizes these as Current, but the original extraction evaluator does not remove the word ?account?. Consequently the strict evaluator counts these representation differences as misses. A separately disclosed policy-equivalence check using the *preexisting* business normalizer gives 20B **13/15** and 120B **11/15**; these are supplementary, not replacements for the frozen 11/15 and 10/15 comparison scores. Field-level records retain both results. B1's 20B response is a correctly evidenced eligible category, not a fabricated approval.

Accepted semantic field claims count non-null returned candidates retained by the production extraction path; rejected counts are source-contract failures, not allegations of fabrication. Independent classification quotations are reported separately. There were no confirmed-conflict challenge documents in this small selection; ambiguity/conflict sensitivity is **not measured**, not claimed 100%. Existing offline conflict regressions remain the supporting evidence for that control. No ungrounded mandatory identifier was accepted and no false approval was observed in the single executed onboarding case.

## Per-case findings

### V05 GST classification

20B returned the correct raw GST label, but its three quotations omitted registration-certificate purpose. Grounded classification therefore failed with UNSUPPORTED_CLASSIFICATION_EVIDENCE. Raw label correctness is not counted as an accepted classification.

120B supplied three independently validated quotations, including page-1 **Annexure to Registration Certificate**, page-2 labelled registration identity and page-3 registration details. Joint evidence was accepted. V05 field extraction was not part of this classification-only comparison task, and no V05 approval is claimed.

### B1 bank and actual onboarding

20B returned **current account** with the exact narrative **who maintains a current account at our Secunderabad Demo Branch**. All six mandatory fields passed. Complete extraction was cached in the 20B-only database.

120B returned **Current** while its exact quote contains lowercase **current**. The frozen source-value matcher is case-sensitive and rejected it with VALUE_NOT_IN_QUOTE. This is a known matching-contract limitation, not evidence that the source lacked the category. No matching rule was relaxed during the comparison. The incomplete 120B extraction was not promoted to complete cache and no 120B onboarding success is claimed.

The prioritized actual B1 workflow used original synthetic PDFs and normal form submission input, not oracle extracted fields or mocked responses. It reused the successful 20B bank extraction, independently processed GST/PAN, reran current business rules/master screening and committed **APPROVED**. Measured workflow latency **179.74 ms**, zero additional API attempts. Database verification found **one run and exactly one approved vendor_master record**. Pending and rejected records were not seeded to manufacture success.

A subsequent normal-router bank repeat returned **complete=true, cache_hit=true**, zero API attempts, **7.24 ms**. This verifies reuse of a complete *live semantic-assisted* extraction, not just a deterministic cache hit. B1_onboarding and B1_warm results are persisted in results.json; the underlying run snapshot/database preserve decision/evidence.

### V04 targeted bank

Both models correctly extracted THAR UNITY BANK with accepted source evidence. One field tested; no full-document or onboarding claim.

### V03 difficult bank

Neither model completed mandatory extraction. Both returned the account-holder quotation headed **Title of Account** and IFSC quotation headed **IFS Code**. The existing role matcher rejected those contexts as UNSUPPORTED_ROLE_OR_INJECTION_CONTEXT; this generic code does not mean the document actually contains an injection. These are validator-vocabulary coverage limitations under the frozen contract, not demonstrated hallucinated identifiers. The comparison did not add synonyms or weaken checks.

120B additionally extracted branch **Lavanhrad New Town**, omitting the source's **Sector 7**. Its quote/value were accepted as source-grounded but the field was incomplete against ground truth. 20B retained the complete multiline branch. Both documents stayed incomplete; no corresponding approval was attempted.

## Latency: provider versus full task

| Task | 20B end-to-end | 120B end-to-end |
|---|---:|---:|
| V05 classification | 705.93 ms | 784.44 ms |
| B1 cold bank extraction | 59,891.21 ms | 1,131.28 ms |
| V04 targeted extraction | 59,113.51 ms | 1,156.53 ms |
| V03 cold document extraction | 59,513.48 ms | 1,357.27 ms |

The approximately 59-second 20B tasks include deliberate conservative rolling-token pacing, not slow model generation. Fixed case order alternated 20B then 120B; waiting before the first model also allowed the second model's rolling window to mature. Therefore end-to-end timing here is scheduling-confounded and must NOT be read as evidence that 120B is 50x faster. All eight actual HTTP round trips were under one second; full values, usage and rate headers are in attempts.json. Results preserve both latency definitions rather than hiding wait time. Actual account headers are captured; no inference HTTP 429 occurred.

## Recommendation and remaining limits

**Retain openai/gpt-oss-20b as the configured prototype model; do not switch production to 120B based on this run.** The primary reason is 20B's complete grounded B1 bank extraction, real committed approval and successful cache reuse; 120B did not achieve complete bank extraction on either tested bank document. The secondary reasons are lower measured token cost and HTTP latency. 120B's superior V05 classification is real but does not establish better overall onboarding reliability.

Neither model is demonstrated broadly reliable: 20B still failed V05 classification, both failed V03 under existing role validators, 120B lost branch information and failed the case-sensitive B1 value contract. Earlier 20B B1 runs also failed, so this single successful comparison cannot establish repeatability. No automatic multi-model routing, production switch, prompt tuning, validation relaxation or architecture redesign was introduced. Retaining 20B is a conservative prototype choice, not a production-readiness certification.

This sample is four development tasks, one realization per model, with no adversarial conflict challenge or statistical confidence interval. Existing safeguards and manual review remain necessary. Future work, if separately authorized, should focus on measured limitations and repeated independent evaluation, not assume a larger model solves validation/context problems.

## Deliverables and checks

- availability.json / preflight_attempts.json: account visibility and both preflight HTTP attempts.
- request_1.json ? request_8.json, attempts.json: credential-free frozen payloads, synthetic responses, sanitized provider metadata, actual token and HTTP timing counters; reasoning text is not saved.
- results.json: cold task results, real onboarding outcome and warm-cache proof.
- field_results.csv, metrics.json, totals.json: post-run accuracy/evidence/completeness/cost measurements.
- identical_input_checks.json / frozen_runtime_hashes.json: fairness and unchanged-runtime evidence.
- budget.json: cumulative attempt/spend limits including preflight.
- Separate per-model SQLite databases; no existing demo database touched.
- evaluation/controlled_model_comparison.py and evaluation/score_model_comparison.py are benchmark-only additions; no production implementation files changed this turn.

Offline verification before live execution: **41 focused semantic tests passed**. Prior full regression baseline: **336 passed / 93% coverage**, not rerun or relabelled as new live results. No mock result was counted as live success. All calls stopped after the planned cases; unused authorization was not consumed for tuning.
