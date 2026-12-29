# Decision policy 5.0 — approved nationwide-scope revision

## Catalogue and exact changes

Policy version is now **decision-5.0**, separately from extraction
`layout-5.0.schema-4`. The former specification remains in [rules.md](rules.md),
[the earlier audit](business_policy_audit.md), and the exact pre-change validator
source is archived at [validators_decision_4_2.py.txt](policy_archive/validators_decision_4_2.py.txt).
Original benchmark results and Claude ground truth are not overwritten.

### GST jurisdiction and tax integrity

The explicit checked-in [jurisdiction reference](../vendorguard/gst_jurisdictions.json)
comes from the [official NIC/GST e-Way Bill state-code master](https://docs.ewaybillgst.gov.in/apidocs/state-code.html),
retrieved 2026-12-28. It supports **36 current states/UT codes plus 97 Other Territory**.
The portal's 99 Other Country entry is documented but excluded from this Indian
corporate onboarding scope. Historical 25 and 28 are absent from the current master;
they are not silently rewritten. Unknown codes, 00, 39, 96, 98 and arbitrary two-digit
numbers do not pass. This is a versioned offline reference, not a live registration
or legal-eligibility lookup. Future reference changes require review/versioning.

New mandatory subchecks:

| Rule ID | Requirement |
|---|---|
| GSTIN_STRUCTURE | 15-character layout, PAN-position character classes, entity sequence, Z marker |
| GSTIN_JURISDICTION | Prefix in the explicit supported Indian jurisdiction master |
| GSTIN_CHECKSUM | Correct base-36 check digit; uncomputable values are UNABLE_TO_VERIFY |
| GSTIN_EMBEDDED_PAN | Embedded corporate PAN format, including fourth letter C |

`GSTIN` remains an aggregate compatibility control, but its generic issue is suppressed
when precise failing subchecks are available. `GSTIN_FORM_PAN`,
`GSTIN_PAN_DOCUMENT_MISMATCH`, PAN-document comparison and independent document/name
controls remain mandatory. A checksum-valid GSTIN does not pass an unsupported
jurisdiction, noncorporate PAN or contradictory identity.

### Banking eligibility

Current (including equivalent Current Account spelling) remains automatically eligible
only with every other mandatory control passing. Cash Credit/CC, Overdraft/OD, Savings
and other unsupported categories are retained accurately and produce
**BANKING_ELIGIBILITY_REVIEW — PENDING, procurement review**. The original
`account_type` control remains blocking, but duplicate applicant messages are suppressed
in favor of the specific eligibility issue. No coercion to Current and no default
reupload or rejection. Exact account/IFSC comparison and shared-account screening
are unchanged. Account length remains configurable through `ACCOUNT_MIN/MAX`
(prototype default 8–18 digits), not a universal banking requirement.

### Registration eligibility

Regular remains automatically eligible. Casual Taxable Person, Composition and other
unsupported categories produce **REGISTRATION_ELIGIBILITY_REVIEW — PENDING,
procurement review**. Original REGISTRATION still blocks unsupported categories;
the specific review issue carries applicant communication. Category alone is not
fraud and does not enable uploads. Supplied applicable expiry violations independently
request current GST evidence. Missing optional expiry is not invented or interpreted
as expiration; unsupported category remains pending for review.

Eligibility flags are **not added to the review-override whitelist**. No reviewer
button silently turns unsupported categories into automatic eligibility. Procurement
can investigate, retain pending, request specific evidence or apply an authorized
configured blocking policy; an exception-approval policy is not implemented.

### Dates

Certificate issue date **may precede** validity start. Calendar validity and ISO
canonicalization remain enforced. Incorporation must not be future and must precede
applicable issue/start chronology. Issue must not be future. Registration must already
be effective; a future start remains pending with an explicit effectiveness message
and no automatic replacement solely for being future-effective. Applicable expiry
must not be past and cannot precede start or issue. Expiration/invalid supplied expiry
requests updated GST evidence. Nonapplicable/absent expiry remains optional as before.

### Addresses

Registered-address comparison now normalizes case, whitespace, line breaks and
non-meaningful punctuation; equivalent tokens are limited and explicit:
`rd → road`, `bldg → building`, `flr → floor`, `apt → apartment`,
`dist → district`, `no → number`. Building/locality/city/state/postal tokens remain.
Numeric slash/hyphen components are preserved (12/3 is not 123). Ambiguous abbreviations
such as St. are not expanded automatically. No fuzzy-only approval. An optional
correspondence address is not compared to the registered address.

## Policy-only evaluation

[Separate revised expectations](../benchmarks/policy_adjusted_expectations_decision_5_0.json)
are evaluation data only. No vendor IDs/outcomes are referenced by production policy.
The [policy-only evaluator](../evaluation/policy_only.py) loads idealized annotated
fields directly into pure business checks and transactional master screening, **never
PDF extraction, semantic routing or the model**. It assumes correct readable typed
evidence/confirmation; it does not prove those properties from real PDFs.

Normalization bridges dataset enum spellings and field names explicitly. V10's
ambiguous account remains null with conflict metadata. The same V01→V10 order and
2026-12-28 reference date are used. Original measured extraction results are retained
separately from ideal-policy counterfactuals:

| Case | Original dataset expectation | Original measured offline | Original-policy ideal fields | Revised expected ideal | Revised actual policy-only |
|---|---|---|---|---|---|
| V01 | APPROVED | PENDING | PENDING | APPROVED | APPROVED |
| V02 | APPROVED | PENDING | PENDING | PENDING: banking | PENDING: banking |
| V03 | APPROVED | PENDING | PENDING | APPROVED | APPROVED |
| V04 | APPROVED | PENDING | PENDING | APPROVED | APPROVED |
| V05 | APPROVED | PENDING | PENDING | APPROVED | APPROVED |
| V06 | APPROVED | PENDING | PENDING | PENDING: banking + registration | PENDING: banking + registration |
| V07 | APPROVED | PENDING | PENDING | APPROVED | APPROVED |
| V08 | PENDING | PENDING | PENDING | PENDING: PAN inconsistency | PENDING: PAN inconsistency |
| V09 | PENDING | PENDING | APPROVED, predecessor absent | PENDING: shared account | PENDING: shared account |
| V10 | PENDING | PENDING | PENDING | PENDING: conflicting account | PENDING: conflicting account |

**10/10 revised ideal-policy expectations match; exactly five controlled approved
master records**. V02/V06 have no document-replacement permission; V08 requests PAN;
V09 only triggers after V01 actually approves in this isolated oracle store. Under
the old policy V01 never approved, hence the old ideal V09 result differs from its
dependency-based dataset label. That is not a fabricated approved seed.

See [comparison.csv](../benchmark_results/policy-5-0-only/comparison.csv),
[original ideal-policy observations](../benchmark_results/policy-5-0-only/original_policy_only.json)
and [revised observations](../benchmark_results/policy-5-0-only/revised_policy_only.json).
These are **business-rule isolation results**, not end-to-end extraction accuracy.

## Small live pilot — completed with early stop

Authorized ceiling: eight attempts including retries, estimated spend $0.03,
`openai/gpt-oss-20b`, same strict prompts and 1,800-token output cap. No full benchmark,
no model substitution or evidence weakening. Pricing checked at
[Groq's official model page](https://console.groq.com/docs/model/openai/gpt-oss-20b):
$0.17/M input, $0.36/M output; no discounted/cached-input pricing assumed.

| Selected development document | Purpose | Actual result |
|---|---|---|
| V05 GST, multipage | Unknown classification, combined extraction | Attempt 1 HTTP 400; one remaining-budget diagnostic received a response, but it failed document/source validation. Classification stayed AMBIGUOUS; no accepted fields. |
| V04 bank narrative | Narrative classification/extraction | Attempt 3 HTTP 400, `json_validate_failed` / `invalid_request_error`; sanitized cause STRUCTURED_OUTPUT_GENERATION_FAILED. |
| V03 bank | Multiple unresolved mandatory fields | NOT RUN after early stop |
| V08 GST | Isolated validity-start field / targeted extraction | NOT RUN after early stop |

**Three actual attempts**, not eight. The second request was a single explicitly
bounded diagnostic/partial-source resume within the same authorization, not a full
benchmark restart. The two HTTP 400s are provider structured-output errors, **not 429
rate limits**. The first error's precise body was not retained and cannot be reconstructed.
The second attempt's response did not pass the then-generic response gate; the exact
failing subcheck is unavailable retrospectively. Diagnostic logging now stores only
safe error code/type/cause and validation categories, never provider prose/credentials.

The pilot stopped rather than spend the remaining five attempts on repeated errors.
No prompt, schema acceptance rule, output cap or model was loosened to force success.
The new live semantic path is **not successfully validated by this pilot**.

Measured usage/latency:

- Attempt 1 HTTP 400: approximately 2,573 ms; usage unavailable.
- Attempt 2 response received: approximately 2,198 ms; **1,126 input + 1,040 output tokens**.
- Attempt 3 HTTP 400: approximately 8,111 ms; usage unavailable.
- Known-usage estimated cost subtotal: **$0.00056582**.
- Conservative tracked cost/reservation including two unknown-usage attempts:
  **$0.00493334**, below the $0.03 planned authorization.
- **Total billed tokens/cost remain unavailable**; unknown usage is not reported as zero.
- No successful complete extraction or complete-cache hit demonstrated live. Attempt 2
  reused the partial source/text cache, but recovered no accepted facts. An additional
  zero-budget offline probe confirmed source-cache hits for both processed documents,
  zero calls and zero retained accepted facts. That is not successful semantic recovery.
- No authoritative conflict appeared in this attempted selection; live conflict
  detection was not exercised. Existing offline regressions cover both known failures.
- Rate headers were captured: token allowance 8,000; request allowance 100 with
  explicit remaining/reset headers. Request-period type is not inferred from those
  numbers. No daily-quota/RPM/TPM exhaustion was observed in this pilot.

Raw sanitized observations: [initial pilot](../benchmark_results/policy-5-0-live-pilot/results.json),
[one diagnostic](../benchmark_results/policy-5-0-live-pilot/diagnostic_attempt.json),
[combined final observations](../benchmark_results/policy-5-0-live-pilot/completed_pilot.json),
[actual request ledger](../benchmark_results/policy-5-0-live-pilot/api_attempts.jsonl),
[zero-budget cache probe](../benchmark_results/policy-5-0-live-pilot/offline_cache_probe.json).

## Files changed in this policy milestone

- [validators.py](../vendorguard/validators.py): reference-based GST subchecks,
  eligibility review rules, date chronology and conservative address normalization.
- [gst_jurisdictions.json](../vendorguard/gst_jurisdictions.json): authoritative offline reference.
- [issues.py](../vendorguard/issues.py): precise GST issues, eligibility/future-effectiveness
  action routing, no unnecessary category-based uploads.
- [workflow.py](../vendorguard/workflow.py): decision-policy version increment only.
- [execution.py](../vendorguard/execution.py), [semantic.py](../vendorguard/semantic.py),
  [document_ai.py](../vendorguard/document_ai.py): sanitized HTTP 400/validation diagnostics;
  no changed prompt, model, evidence acceptance or retry policy to improve pilot scores.
- [policy_only.py](../evaluation/policy_only.py), [pilot_policy_v5.py](../evaluation/pilot_policy_v5.py),
  [test_policy_v5.py](../tests/test_policy_v5.py): isolated evaluator, bounded pilot and regressions.
- Revised expectation file, original validator archive, this report and evaluation artifacts.

## Remaining restrictions / next steps

Private limited corporate PAN scope, independent identity/source/classification checks,
checksums, conflicts, contact validation, duplicate/prohibited/shared-bank screening,
authorization, resubmission controls and transactions remain mandatory. Unsupported
account/registration categories cannot autoapprove; no new human override was added.
Foreign/historical jurisdictions remain outside this current reference/scope.

Extraction remains the bottleneck: the policy-only five approvals do **not** mean five
real onboarding approvals. Investigate strict document-output generation and precise
classification-evidence rejection using offline captured/test examples before any
new paid run; do not infer a token-limit cause from missing usage. A new pilot needs
separate authorization after those findings, not the remaining attempts used blindly.

No deployment or push. Final full-suite figures: [milestone verification report](policy_5_0_verification.md).
