# Focused semantic validation and implementation

## Implementation

Policy remains decision-5.0. No deployment or push. Production changes: vendorguard/document_ai.py separates uncertain classification from extraction; known types skip semantic classification. Classification uses a closed dedicated schema with GST/PAN/BANK/OTHER/UNKNOWN/AMBIGUOUS; unresolved results stop extraction. Extraction schemas contain only requested canonical fields of the validated document type, without classification metadata. Isolated missing fields still use targeted extraction.

vendorguard/semantic_protocol.py adds classification-purpose instructions and field definitions distinguishing constitution/registration, issuance/effectiveness/expiry, bank certification, account/MICR/customer IDs, legal/trade names and business/branch addresses. Exact contextual quotes and narrative-role evidence remain required. vendorguard/semantic.py applies those definitions to targeted requests, rejects constitution as registration category and bank certification as GST issuance. vendorguard/evidence.py explicitly excludes reference-only classification proof. No upload slot, form values, master values or ground truth enter model requests. Independent full-source conflicts and all existing evidence requirements remain.

Versions: semantic-3.2 and layout-5.2.schema-6. Cached evidence generated with earlier protocols cannot be silently reused. Existing cache-version, partial recovery and conflict tests remain passing.

Tests updated: tests/test_m2.py, tests/test_architecture_v5.py and tests/test_semantic_reliability.py. Added observed reference-only, registration/date role, value-only, narrative evidence and UNKNOWN-stop regressions. Old combined-call mocks now represent two separate requests without changing business expectations.

Harness: evaluation/final_semantic_validation.py; shared evaluation/semantic_diagnostic.py guard now permits explicitly configured limits while retaining the original six-attempt default. Global live allowance was 12 attempts including retries / $0.05 estimated; actual execution used three attempts. The initial harness supplied an unsupported workflow budget keyword, causing a local TypeError. That harness error was fixed; remaining stages continued with the original request ledger and cumulative spend, without replaying earlier requests.

## Offline results

330 passed, 5 preexisting SWIG warnings, 50.89 seconds; 93% statement coverage. Full output: ../semantic-reliability-offline/separated_tests.txt. Focused protocol/architecture rerun: 61 passed. Ruff passed. Original fixture integrity passed: 13 PDFs, 15 pages and five case contracts. No original dataset answers or policies were changed.

## Live plan and actual results

Authorized model: openai/gpt-oss-20b. Sequential requests, bounded retries and pacing; no automatic model switching. Original plan: targeted prior bank success; dedicated prior GST classification; GST extraction only if classification validates; complete extraction/cache repeat; isolated actual synthetic onboarding. Maximum 12 attempts / $0.05 estimated. At $0.17/M input and $0.36/M output, allowance uses serialized-input byte proxy plus output cap; per-attempt reservation prevents exceeding the configured estimate. Actual counters below supersede estimates.

- Targeted V04 bank_name: succeeded with strict local and original-page evidence checks. 580 input / 82 output tokens, HTTP round trip 708.48 ms.
- V05 GST classification: valid structured JSON, but rejected by classification evidence validation. Quote was exactly `Registration No.\n29AAFCN8013K1Z6` on page 2. This is real source text but insufficient under the current class-discriminating evidence contract. No GST extraction was requested after rejection. 801 input / 68 output tokens, 568.81 ms round trip.
- B1 narrative-bank actual onboarding: one document-specific extraction request. 641 input / 184 output tokens. Model returned account_type null, so onboarding correctly remained PENDING, no approval fabricated. Other returned claims were not used to excuse the missing mandatory field. Partial recovery/full semantic warm reuse remains unproven.
- Separate A1 actual deterministic onboarding: APPROVED, committed in deterministic-onboarding.db, zero model calls. All three documents complete. Normal-router repeat: three complete cache hits, zero additional calls. This is deterministic-path evidence, NOT a successful semantic full-document/cache claim.

Total actual usage: 2,022 input / 334 output tokens, estimated $0.00046398. Three attempts, zero retries, no provider errors. Actual provider latency and sanitized rate-limit headers are retained in attempts.json. Request/response JSON and isolated databases are preserved. No email delivery was invoked. No additional paid calls will be made in this execution.

## Limitations and next step

Separating classification removed unrelated-field response schemas, but does not establish live classification or complete semantic extraction reliability. V05 still lacks a sufficiently class-discriminating model quotation; registration-number evidence is correctly insufficient in isolation. B1 account-type interpretation remains unresolved. Semantic complete warm-cache recovery was not demonstrated; deterministic complete caching and end-to-end application commit were demonstrated separately.

Recommended next work is offline analysis of class-purpose context selection and narrative account-category evidence, with mocked tests. Do not loosen classification/evidence requirements or infer a mandatory field merely to obtain approval. Any further live iteration should be separately scoped; the unused attempt allowance was not consumed to optimize against these documents.
