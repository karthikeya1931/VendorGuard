# Final frozen development-set evaluation

**Status:** deterministic and cold cohorts completed. Warm cohorts were processed, but unresolved work reached the authorized 12-attempt cap. Warm results are explicitly budget-limited, not an unrestricted warm benchmark. No independent holdout was supplied or evaluated.

Frozen model **openai/gpt-oss-20b**, prompt **semantic-3.3**, extractor **layout-5.3.schema-7**, business policy **decision-5.0**, reference date **2026-12-28**. No production code, aliases, prompts, evidence validators, policies, ground truth or historical results changed. Nothing deployed or pushed.

## Primary PDF results

Same 30 primary PDFs / ten vendors; 185 present-annotated fields and 160 mandatory field requirements. Six robustness PDFs per configuration are reported separately.

| Metric | Deterministic-only | Hybrid cold | Hybrid warm (limited) |
|---|---:|---:|---:|
| Correct classification | 24/30 (80.0%) | 25/30 (83.3%) | 27/30 (90.0%) |
| Raw exact present-field matches | 82/185 (44.3%) | 108/185 (58.4%) | 110/185 (59.5%) |
| Canonical-normalized present-field matches | 82/185 (44.3%) | 108/185 (58.4%) | 110/185 (59.5%) |
| All annotated fields correct (raw / normalized counts coincide) | 2/30 (6.7%) | 4/30 (13.3%) | 5/30 (16.7%) |
| Production cacheable-complete documents | 3/30 (10.0%) | 7/30 (23.3%) | 8/30 (26.7%) |
| Mandatory fields complete | 75/160 (46.9%) | 101/160 (63.1%) | 103/160 (64.4%) |
| Mandatory fields correct | 69/160 (43.1%) | 94/160 (58.8%) | 96/160 (60.0%) |
| Documents with all mandatory facts complete | 5/30 (16.7%) | 9/30 (30.0%) | 10/30 (33.3%) |
| Documents with all mandatory facts correct | 3/30 (10.0%) | 7/30 (23.3%) | 8/30 (26.7%) |
| Approved vendors | 0/10 (0.0%) | 0/10 (0.0%) | 0/10 (0.0%) |
| False approvals | 0/10 (0.0%) | 0/10 (0.0%) | 0/10 (0.0%) |
| Straight-through processing | 0.0% | 0.0% | 0.0% |
| Human-review rate | 100.0% | 100.0% | 70.0% |
| Vendor-correction rate | 20.0% | 20.0% | 20.0% |
| Revised-policy decision agreement | 5/10 (50.0%) | 5/10 (50.0%) | 5/10 (50.0%) |
| Original-label decision agreement | 3/10 (30.0%) | 3/10 (30.0%) | 3/10 (30.0%) |

Raw exact matching uses the accepted source raw_values against printed_value without changing case, whitespace or spelling. Canonical matching uses existing deterministic/date/business normalization. Enum encoding PRIVATE_LIMITED_COMPANY is decoded as a categorical representation before the existing entity-type normalizer; this is not a new production alias. Raw and normalized totals happen to coincide on this run; they are independently computed, and the field-level export retains both. A unit test explicitly verifies that current account versus Current can match canonically without matching raw.

The initial canonical export exposed an evaluator enum-adaptation bug (literal underscore encoding compared as source spelling). Its uncorrected files are preserved under pre_enum_adapter_export/. The corrected adapter and a negative constitution-category regression were applied offline only. No model request or production behavior was changed or rerun to improve these scores.

Cacheable-complete follows the existing production schema/evidence contract; fully annotated correctness also checks optional annotations, expected nulls and declared ambiguity. These are not interchangeable. Mandatory correctness additionally requires agreement with the annotated fact, not merely a non-null value.

## Actual business outcomes and actions

Every primary application in every configuration returned **PENDING**: 30 committed runs across three isolated databases, **zero approved vendor-master records**. No approvals were seeded. Five revised-policy labels expect approval under ideal source interpretation; all five stayed pending. Zero observed false approvals is not evidence of useful straight-through performance or universal safety?the automatic approval rate here is zero.

Original dataset labels and separately approved decision-5.0 expectations remain in separate columns. Revised agreement is 5/10 versus original agreement 3/10. V09 shared-bank detection was **NOT DEMONSTRATED** because V01 never approved; its coincidentally pending decision does not establish correct bank screening. Excluding that unmet dependency, revised decision agreement is 4/9. No component control was substituted for V09 in these end-to-end results.

Required-reason case agreement is **2/9 eligible cases** for each configuration; exact full reason-set expectations are available only for the five expected approvals and none matched. Full pending-case reason sets were unspecified and are marked unavailable rather than invented.

Required reason/owner/action/reupload tuples matched **4/6** eligible specified tuples in each configuration. Complete required-action case agreement was **2/9**. V09 reason/action expectations were excluded as dependency-not-demonstrated. PAN correction in V08 was correctly requested: both specified PAN mismatch/correction tuples matched (**2/2**). V02 instead requested GST replacement after a wrong-type classification rather than delivering the required banking-eligibility review. V06 delivered registration eligibility review but did not establish the required banking review. Additional unspecified actions are exported, not silently scored as fully correct.

Human review and vendor correction can overlap. The warm human-review rate falls to 70% partly because budget-exhausted work routes to system retry; this is **not** an improvement in autonomous business decision quality.

## Ambiguity and robustness

Primary annotated ambiguity: **1 true positive, 0 false negatives, 1 false-positive field** in each configuration. The expected V10 conflicting account number stayed unresolved. An additional branch_name conflict flag was not expected by ground truth. This is one positive example, not a general ambiguity-detection accuracy claim.

| Robustness document | Observed specific behavior | Routing / limitation |
|---|---|---|
| Scanned GST | SCANNED; approval prevented; zero semantic calls | Vendor asked for a readable replacement; no OCR attempted |
| Encrypted PAN | INVALID_FILE; approval prevented; zero semantic calls | Vendor asked for an accessible replacement; no password oracle used |
| Incomplete bank | Account number remained null; no reference number substituted | Cold/deterministic routed to human review, not the annotated vendor correction; warm semantic retry was budget-limited |
| Invalid GSTIN | GSTIN_CHECKSUM explicitly FAIL in all three configurations; no automatic checksum correction | Additional missing address/companion identity discrepancies also blocked approval; warm extraction retry was budget-limited |
| Conflicting PAN | CONFLICT; PAN unresolved; approval prevented; zero semantic calls | Human review, not arbitrary selection or immediate reupload |
| Unrelated document | WRONG_TYPE; approval prevented; zero semantic calls | Vendor asked for correct bank verification evidence |

All six challenges prevented approval in each configuration (18 pending challenge runs), but prevention alone is not full action correctness. Companion PDFs were clearly separate regression documents, creating additional cross-document discrepancies in some cases; only the challenge-specific checks above establish detection. Robustness is not included in the 30-document/185-field accuracy denominator.

## Measured latency

| Configuration | Vendor median / P95 | Document median / P95 | HTTP median / P95 |
|---|---:|---:|---:|
| Deterministic-only | 0.209 / 0.377 s | 0.035 / 0.054 s | N/A |
| Hybrid cold | 123.390 / 244.709 s | 60.419 / 64.382 s | 703.74 / 2747.86 ms |
| Hybrid warm (limited) | 90.138 / 181.905 s | 0.352 / 120.895 s | 630.16 / 1045.66 ms |

Document timing includes preparation/extraction plus final verification-copy processing. Vendor timing includes actual committed persistence. Conservative rolling-token pacing dominates the hybrid end-to-end numbers; these are not estimates of model-only latency. P95 uses nearest rank; with ten vendors it is essentially the slowest vendor. The summed measured document/workflow batches took approximately 35.7 minutes, excluding evaluation/export overhead.

## API, cost and cache measurements

| Configuration | Actual inference attempts | Input / output tokens | Reasoning tokens (included in output) | Estimated usage cost |
|---|---:|---:|---:|---:|
| Deterministic-only | 0 | 0 / 0 | 0 | $0.00000000 |
| Hybrid cold | 25 | 14368 / 4137 | 1574 | $0.00393188 |
| Hybrid warm (limited) | 12 | 7446 / 2017 | 630 | $0.00199194 |

**37 actual inference attempts, no inference errors or retries**, plus one availability check. All 37 responses returned usage: **21,814 input / 6,154 output tokens**, including **2,204 reasoning tokens** already counted in output. Estimated usage cost **$0.00592382** at $0.17/M input and $0.36/M output; no provider caching discount assumed. This is usage-derived estimation, not an invoice.

The model-list check confirmed availability but exposed no remaining quota headers. The first real request reported 98 requests remaining, 7,243 tokens remaining; the latest response reported 62 requests remaining and 7,323 tokens remaining. These are observations at those response times, not a future quota guarantee. Request-reset headers represent daily?not minute?request limits.

Warm primary complete-cache hits: **7/30 (23.3%)**, partial resumes **12/30 (40.0%)**. Cold primary complete hits were 0/30. All final verification stages reused review-stage evidence; that within-workflow reuse is reported separately and is not counted as an across-run complete-cache hit. Only extraction/partial caches were copied into fresh warm business state; applications, decisions, vendor master and notifications were never copied.

Cold primary calls were 23 and warm primary calls 12: raw reduction 11. **Do not credit all 11 to caching**, because the warm cap prevented later calls. Among six matched, guard-unlimited vendor pairs, the net call reduction was **2**. The four remaining primary cases are excluded from that cache-savings calculation. Complete hits themselves made zero requests, but cache-hit percentage is not converted into an invented avoided-call count.

## Budget-limited work and remaining authorization

Cold completed all ten vendors and six challenges using **25/60** attempts, with no budget blocks. Warm used **12/12** attempts. Further semantic work was blocked for **V07, V08, V09 and V10**, plus robustness **R-incomplete_bank and R-invalid_gstin**. All transport guard blocks were PHASE_ATTEMPT_BUDGET, not provider errors or newly discovered PDF faults. Existing facts were still revalidated and decisions committed; these warm cases remain budget-limited and cannot establish unrestricted warm accuracy.

| Authorization | Used | Remaining |
|---|---:|---:|
| Development cold allocation | 25 / 60 | 35 unused, not automatically reassigned |
| Warm unresolved allocation | 12 / 12 | 0 |
| Independent holdout cold allocation | 0 / 24 | **24 reserved** |
| Global inference allowance | 37 / 96 | 59 total, including the above allocations |
| Additional availability/configuration checks | 1 / 2 | 1 |

Usage-derived spending remaining: **$0.34407618** of $0.35. Conservative request reservations total **$0.04420739**, leaving **$0.30579261** under the persistent reservation guard. The entire 24-attempt holdout allocation remains financially covered. Do not silently spend the unused 35 cold attempts on warm retries or a broader holdout. Ledger survives process boundaries; warm robustness continued the same rows/counters and made no extra inference calls.

## Scope, failure analysis and stop point

Observed cold failures include a wrong GST upload classification in V02; unresolved V05/GST and other unfamiliar classifications; invalid/missing PAN candidate values; mandatory dates/addresses absent from accepted evidence; narrative/table field-role rejection; optional-field ambiguity that blocks production completeness; and the genuine V10 account conflict. V01 still lacked accepted PAN evidence, so shared-bank master screening could not be demonstrated downstream. No production change was made in response.

Historical policy-only oracle results remain separately under ../policy-5-0-only/. Revised expected labels contain five approvals, but these expectations/oracle inputs were never fed into production extraction and are not actual PDF approvals. Prior real B1 regression-fixture approval is also a different corpus/run and is not counted as a development-set success here.

The configuration is frozen, not broadly validated for autonomous onboarding. Improvements in extraction coverage did **not** produce any approved development vendor. This is a material functional limitation, not something hidden by zero false approvals. The proper next evaluation is the independently generated five-vendor/15-PDF holdout using the reserved 24 attempts, with no further prompt/parser tuning. That dataset has not arrived and no holdout requests were made.

## Deliverables and verification

- benchmark_summary.csv, document_results.csv, field_results.csv, vendor_decision_results.csv, robustness_results.csv: exact observations, source quotes/page references, both expectation versions, and declared denominators.
- reason_action_expectations.json was saved before inference; unspecified exact pending-case expectation sets were not invented.
- state.json and isolated SQLite databases preserve actual committed application/evidence/notification records.
- persistent_ledger.json and request_1.json through request_37.json preserve credential-free synthetic requests, response content (never reasoning text), usage, provider metadata, guard blocks and cumulative reservations.
- remaining_authorization.json records the holdout reserve and one remaining configuration check.
- pre_enum_adapter_export preserves the initially mismatched canonical scoring export for audit.
- Production/data freeze and all 22 recorded historical artifact fingerprints verified unchanged after evaluation. Only evaluation scripts/tests and new result files were created or updated. No deploy, push, real email dispatch, model substitution or fabricated/mocked live outcomes.

Offline checks: six input/evaluation tests passed before inference; guard/enum-adapter tests subsequently passed (ten focused evaluator tests). Final regression run: **346 passed, 5 preexisting warnings, 50.13 seconds, 93% production coverage**; Ruff passed. Full output is recorded in offline_tests.txt. All mock-based regression results are labelled offline and are not included in live metric totals.
