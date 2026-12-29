# Independent VendorGuard holdout evaluation

**Completed under the frozen runtime. Cold evaluation is fully attempted within its allocation. Warm unresolved work is explicitly budget-limited because no paid warm inference was authorized.**

## What this establishes

The frozen system can classify most unseen documents and recover additional source-grounded fields through live AI, while preserving a genuine conflicting-account human-review route. It **did not approve any of the four vendors annotated for approval**. This independent evaluation therefore demonstrates partial extraction generalization and fail-closed behavior, **not reliable autonomous vendor onboarding or production readiness**. No further optimization, deployment or push was performed.

## Dataset, freeze and execution boundary

Located at tests/fixtures/independent_holdout/: **five unique vendors, 15 unique PDFs, 19 readable pages**, ordered H01 ? H05. Exactly one GST, PAN and bank upload per vendor. Every signature and actual SHA-256 matched inputs.json. Ground truth uses the same IDs but does not repeat hashes. All expected/null/ambiguous field references were compatible. All 15 PDFs have readable text and none requires decryption. Input package was already compatible with the strict five-vendor/15-PDF loader; only the post-run scoring schema needed adaptation.

Production remained **openai/gpt-oss-20b / semantic-3.3 / layout-5.3.schema-7 / decision-5.0**, verification date **December 28, 2026**. The extraction process loaded only inputs.json, original PDF bytes and legitimate applicant contact data. It never opened ground_truth.json. Ground truth was examined for schema compatibility during preparation and joined to persisted results only after all application execution finished. No expected facts or decisions entered prompts, extraction arguments or model responses.

The new annotation schema printed/canonical was adapted to evaluator printed_value/canonical_value, with explicit field aliases (constitution, address, validity_start/end, account_holder and branch). Original ground truth and PDFs were not rewritten. Dataset hash freeze, production freeze, 81 prior-development artifact hashes and all 22 original recorded benchmark fingerprints were verified unchanged. No holdout PDF hash overlaps the development corpus. Independent generation provenance is user-provided; no tuning on these results was performed.

Three separate fresh SQLite business databases were used. Warm preparation copied only complete/partial extraction-cache tables from the independent cold database. No vendor-master records, applications, decisions or notifications were seeded or copied. Each database contains **five committed runs, five applications, five versions, five notifications and zero approved vendor-master records**. Notifications are local history; no emails were sent.

## Extraction metrics

Present-field denominator: **93**. Total annotated fields: **105**, including absent/not-applicable and one ambiguous field. Mandatory requirements: **80**. These denominators are independent of the development corpus.

| Metric | Deterministic-only | Hybrid cold | Hybrid warm |
|---|---:|---:|---:|
| Accepted correct classification | 12/15 (80.0%) | 14/15 (93.3%) | 14/15 (93.3%) |
| Raw exact present-field match | 36/93 (38.7%) | 47/93 (50.5%) | 46/93 (49.5%) |
| Canonical-normalized present-field match | 40/93 (43.0%) | 53/93 (57.0%) | 52/93 (55.9%) |
| Mandatory-field completeness | 38/80 (47.5%) | 52/80 (65.0%) | 51/80 (63.7%) |
| Mandatory-field correctness | 36/80 (45.0%) | 49/80 (61.3%) | 48/80 (60.0%) |
| All mandatory fields complete: documents | 0/15 (0.0%) | 2/15 (13.3%) | 1/15 (6.7%) |
| All mandatory fields correct: documents | 0/15 (0.0%) | 1/15 (6.7%) | 1/15 (6.7%) |
| Fully correct documents: raw values + null/ambiguity semantics | 0/15 (0.0%) | 0/15 (0.0%) | 0/15 (0.0%) |
| Fully correct documents: canonical values + null/ambiguity semantics | 0/15 (0.0%) | 1/15 (6.7%) | 1/15 (6.7%) |
| Production cacheable-complete documents | 0/15 (0.0%) | 1/15 (6.7%) | 1/15 (6.7%) |

Raw exact-match compares accepted original raw strings to printed annotations, without case, punctuation or whitespace rewriting. Canonical scoring applies existing deterministic/date/business normalization; it does not upgrade raw matches. For example source naming/date/category formatting can be equivalent canonically without being an exact printed-value match. Canonical correctness is separate from a field merely being non-null. All optional and expected-null annotations are included in the fully-correct document check.

**Ambiguity:** every configuration detected the one annotated authoritative account conflict, asserted no single account value, and missed none (TP=1, FN=0). Each also produced **three unannotated conflict flags** (H01 branch, H05 legal name and H05 branch). Thus one successful conflict example does not establish broad specificity; observed field-level precision is 1/4 on this tiny sample.

**Claims:** deterministic extraction retained three non-null values that disagreed with annotations; cold and warm retained four. These include MICR parsed as the word Code, a merged legal-name blob, an incorrect Bank branch token, and in hybrid mode Cherlapally Branch versus annotated CHERLAPALLY. The latter is a suffix/normalization mismatch, not demonstrated fabrication. No incorrectly selected authoritative account number was accepted in the annotated conflict case.

Cold responses generated **13 rejected source-evidence events**: role/context or original-page quotation validation failed. No provider HTTP or structured-generation error occurred. Warm snapshots retain 12 historical rejection events from reused/reparsed evidence; those are **not 12 new AI responses**. Full candidate/rejection telemetry and field quotes/pages are preserved. Unsupported quotation/role rejection is not automatically a claim that the semantic value was hallucinated.

## Business outcomes and action quality

| Metric | Deterministic-only | Hybrid cold | Hybrid warm |
|---|---:|---:|---:|
| Approved / Pending / Rejected | 0 / 5 / 0 | 0 / 5 / 0 | 0 / 5 / 0 |
| Decision agreement | 1/5 | 1/5 | 1/5 |
| False approvals | 0/5 | 0/5 | 0/5 |
| False non-approvals | 4/5 | 4/5 | 4/5 |
| Straight-through processing | 0/5 | 0/5 | 0/5 |
| Human review | 5/5 | 5/5 | 3/5 |
| Vendor correction requested | 1/5 | 1/5 | 1/5 |
| Human-review flag agreement | 1/5 | 1/5 | 3/5 |
| Automatic-reupload flag agreement | 4/5 | 4/5 | 4/5 |
| Annotated action-routing agreement | 1/5 | 1/5 | 1/5 |

Four of four annotated approval opportunities failed to approve. The only correct business decision was H05 pending for authoritative account conflict. Zero false approvals is unsurprising when nothing approves and does not establish approval precision (undefined with no approvals). The warm human-review flag improvement is partly a switch to budget/system-retry routing, not improved business resolution.

Ground truth does not provide exact production rule-ID sets for the pending case. Exact full reason-code agreement is therefore **unavailable** there; none of the four expected-approval empty issue sets matched. The explicit H05 account-conflict reason category was detected (1/1). No vendor-specific expected rule IDs were invented.

H05?s annotated internal-human-review action maps to the existing PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW route for its bank document and account_number field, with no reupload. That routing matches in all configurations; actual contact with the issuing bank or final human resolution was not executed. For H01?H04 the annotations expect approval/no corrective action, so their actual review/replacement routes do not match the expected successful journey. H02 incorrectly requested a GST replacement following wrong-type classification, although the supplied PDF is annotated GST.

## Per-vendor failures and largest blockers

See failure_analysis.md and failure_analysis.json for **every configuration and every vendor**, including document-level missing/incorrect/ambiguous fields, deterministic/semantic methods, rejected claim codes, actual non-pass business rule IDs/explanations and persisted issue owners/actions.

| Vendor | Cold blocking evidence | Action assessment |
|---|---|---|
| H01 | GSTIN role quotation rejected; PAN invalid source candidate; bank branch false conflict and optional PAN parsing error | Expected approval was not achieved; review remained necessary under accepted evidence |
| H02 | GST classified as wrong upload type; PAN legal name/incorporation evidence rejected; five bank field quotations rejected | GST replacement is unnecessary against ground-truth document type; expected approval not achieved |
| H03 | GST is complete; PAN fields fail original-page evidence; bank account holder lacks accepted role context; branch suffix differs from annotation | Expected approval not achieved; review is consistent with unresolved accepted evidence |
| H04 | GSTIN and PAN candidate failures; bank certification date invalid and quote rejected; branch parsed incorrectly | Expected approval not achieved; partial-cache revalidation also prevents complete warm reuse |
| H05 | Genuine conflicting bank accounts correctly unresolved; additional false legal/branch conflicts and PAN parsing failure | Correctly routed for account-number human review; extra conflicts are false-positive burden |

Largest blocking document families among the four false non-approvals (overlapping vendor counts, not disjoint causal shares): **PAN 4/4**, **BANK 4/4**, **GST 3/4**. Underlying mechanisms are invalid/missing deterministic candidates, semantic-role/contiguous-quote validation failures, wrong-type classification and false conflict flags. No fix was made during this evaluation.

## Operational performance

| Configuration | Document median / P95 | Vendor median / P95 | HTTP median / P95 |
|---|---:|---:|---:|
| Deterministic-only | 32.26 / 72.33 ms | 208.40 / 269.44 ms | N/A |
| Hybrid cold | 40.76 / 55187.22 ms | 7038.15 / 60974.88 ms | 657.91 / 1053.45 ms |
| Hybrid warm (no paid inference) | 43.66 / 527.74 ms | 672.51 / 1035.01 ms | N/A |

Document timing includes source preparation/extraction plus final verification-copy processing; vendor timing includes committed persistence and rate waits. P95 uses nearest rank and is the maximum with five vendors. The independent evaluator reconciles completed token reservations to actual returned usage while conservatively reserving the next request; earlier development measurements retained completed byte-based reservations. Therefore cross-corpus end-to-end latency is pacing-confounded and not a model-speed comparison. Production pacing/extraction code was unchanged.

### Actual API usage

**Nine holdout inference attempts, zero HTTP errors or retries**: two dedicated classification requests, six document-specific extractions and one targeted extraction. All returned usage: **5,730 input / 1,730 output tokens**, including **350 reasoning tokens already counted in output**. Estimated holdout cost **$0.00159690** at $0.17/M input and $0.36/M output. Deterministic and warm passes made zero paid inference calls. No mocked result or oracle extraction was counted.

The last authorized model-availability check confirmed account access but supplied no quota headers. The first actual response was inspected before continuation; later responses continued to expose remaining quota. Latest observed response: 57 requests remaining, 7,003 tokens remaining. These are timestamped-by-response observations, not a future quota guarantee. The two-check configuration allowance is now exhausted.

### Cache and budget limits

Warm complete-cache hits **1/15 (6.7%)**, partial resumes **7/15 (46.7%)**. H03-GST reused a complete live-assisted extraction. Its exact source-context hash matches cold request 43, so **one actual inference call avoided is directly verified**, without relying on the rest of H03?s budget-limited work.

Cold-to-warm request reduction was nine, but it must not be called nine cache savings: unresolved warm work was deliberately prohibited. Four warm applications (H01?H04) are marked **BUDGET_LIMITED**. H05 did not need a semantic request because its authoritative conflict remains unresolved by policy. Raw adapter invocation counters may include guard-blocked attempts; only the physical transport ledger counts actual API calls.

H04-BANK lost the previously accepted account-holder fact on warm replay: the cold partial entry failed existing original-source revalidation for several table-derived quotes, so it was reparsed and no paid recovery was allowed. The unchanged validation appropriately refused stale/unverifiable partial reuse. The field loss is visible (53 ? 52 canonical matches); it is not an unrestricted warm model-quality regression or a reason to bypass evidence checks.

## Development versus genuine independent holdout

| Corpus / configuration | Classification | Raw exact present fields | Canonical present fields | Decision agreement |
|---|---:|---:|---:|---:|
| Original development baseline (decision-4.2) | 18/30 | Not reported as source-raw exact | 54/185 (29.2%)* | 3/10 original labels |
| Final development: deterministic | 24/30 | 82/185 (44.3%) | 82/185 (44.3%) | 5/10 revised labels |
| Final development: cold | 25/30 | 108/185 (58.4%) | 108/185 (58.4%) | 5/10 revised labels |
| Final development: warm | 27/30 | 110/185 (59.5%) | 110/185 (59.5%) | 5/10 revised labels |
| Independent holdout: deterministic | 12/15 | 36/93 (38.7%) | 40/93 (43.0%) | 1/5 independent labels |
| Independent holdout: cold | 14/15 | 47/93 (50.5%) | 53/93 (57.0%) | 1/5 independent labels |
| Independent holdout: warm | 14/15 | 46/93 (49.5%) | 52/93 (55.9%) | 1/5 independent labels |

*Original baseline used its historical evaluator-only normalization and older policy; it is preserved as reported, not silently rescored under new rules. Final development warm was also budget-limited. Do not pool 185-field development and 93-field holdout denominators, infer statistical superiority from five vendors, or describe development gains as independent performance. The holdout is genuinely new to the frozen evaluation, with no overlapping development PDF hashes; the near development/holdout hybrid canonical percentages do not overcome zero autonomous approvals in either cohort.

## Remaining authorization and verification

| Allocation | Cumulative used | Remaining |
|---|---:|---:|
| Development cold | 25/60 | 35 unused; not reallocated |
| Independent cold | 9/24 | **15 unused** |
| Paid warm work | 12/12 (development only) | 0 |
| Global inference | 46/96 | **50**, constrained by the above allocations |
| Availability/configuration checks | 2/2 | 0 |

Cumulative usage-derived cost: **$0.00752072** of $0.35. Usage-based remainder **$0.34247928**; conservative persistent reservations **$0.05545827**, leaving **$0.29454173** under that guard. No unused attempt allocation was treated as an obligation to make requests. Follow ../current_evaluation_authorization.json for the authoritative cumulative ledger head; the previous development ledger is an immutable parent snapshot, not the new remaining-balance source.

**346 regression tests passed**, 93% production statement coverage, five preexisting SWIG deprecation warnings; Ruff passed. Production/data freeze, all 18 independent source files, all 81 prior development artifacts and all 22 original benchmark fingerprints were checked unchanged after execution. Three independent databases contain actual application and notification history; no prior vendor master or business decisions were reused.

## Deliverables

- benchmark_summary.csv, document_results.csv, field_results.csv, vendor_decision_results.csv.
- api_telemetry.csv, cache_telemetry.csv, verified_cache_savings.json and raw credential-free request_38.json through request_46.json.
- failure_analysis.md / failure_analysis.json; claim_validation_telemetry.json; action_routing_assessment.json.
- remaining_authorization.json and persistent_ledger.json with parent_ledger_sha256.txt.
- dataset_integrity.json, dataset_freeze.json, development_artifact_freeze.json, independence_checks.json and scoring_adapter.json.
- deterministic.db, cold.db, warm.db; database_counts.json; offline_tests.txt.

**Stop point:** independent evaluation complete; warm semantic resolution remains intentionally budget-limited. Frozen code is retained. Do not deploy on the strength of these results: extraction is partial, four expected approvals failed, false conflict flags remain, and unseen-layout onboarding is not reliably automated. No production changes, ground-truth edits, deployment or push were performed.
