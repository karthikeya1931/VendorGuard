# Approved live semantic diagnostic

Model: openai/gpt-oss-20b. Three actual HTTP attempts, zero retries, zero provider errors, all finish reasons stop. No further calls made. Business policy remains decision-5.0.

| Stage | Measured result |
|---|---|
| A | Minimal strict structured response passed local validation; 121 input / 42 output tokens; provider round trip 633.69 ms |
| B | Targeted bank_name passed strict schema and original-page quotation/role validation; 524 input / 68 output tokens; round trip 546.95 ms |
| C | Combined response passed JSON/Pydantic validation but failed classification evidence: UNSUPPORTED_CLASSIFICATION_EVIDENCE; 984 input / 336 output tokens; round trip 908.69 ms |
| D | NOT DEMONSTRATED: C was incomplete, therefore no successful complete extraction to replay |

Total returned usage: 1629 input and 446 output tokens; 94 reported reasoning tokens are included in the output count, not added again. Estimated usage cost: $0.00043749 at $0.17/M input and $0.36/M output. Conservative reserved allowance: $0.00276237. These are not a billing invoice. Request pacing adds time: transport audit for B includes approximately 5.86 seconds including pacing, whereas its measured HTTP round trip was 546.95 ms.

## Confirmed remaining failure

C classified GST using the exact page-2 quotation `Doc Ref NBI/GST/000017`. That quotation exists on that page, but a document reference containing GST is not sufficient under the current lexical classification-evidence contract. Thus this was not fabricated text, a wrong page, malformed JSON, provider rejection or observed truncation. It was unsupported classification proof. No evidence checks were relaxed.

The retained C claims additionally reveal semantic-role problems: registration_type was populated with a company constitution value, and certification_date was supplied instead of the GST issue_date. Several quotes contained only values without role-bearing labels. Since classification validation failed first, no claim was accepted; later field-level failures are potential downstream failures, not reported as executed validation results. Raw claims remain available for audit.

The pilot demonstrates provider compatibility for these three new requests, not reliable combined extraction or universal compatibility. It does not prove why the old provider failures occurred. B is an isolated targeted success, not complete bank-document extraction or a cache benchmark. Partial-cache recovery and complete warm-cache reuse remain unverified live in this diagnostic.

## Artifacts and next step

`attempts.json` retains synthetic response JSON, actual usage and sanitized rate-limit headers. `results.json` retains validation stages and extraction state. `request_1.json` through `request_3.json` retain credential-free input payloads. `diagnostic.db` is isolated. No original results were overwritten, no email sent, no business workflow/policy changed, and nothing pushed or deployed.

Recommended next work: offline prompt/schema refinements that explicitly require class-discriminating quotations, detected-type-specific field roles and label-bearing evidence, then mocked role-regression tests. Do not loosen classification or source validation merely to accept these responses. Any further live requests require a separately agreed diagnostic scope; no full benchmark was run.
