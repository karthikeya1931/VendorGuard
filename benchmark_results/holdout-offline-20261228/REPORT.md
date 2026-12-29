# VendorGuard holdout: deterministic-only benchmark

## Scope and reproducibility

Run on the frozen application baseline `3c2ade5`, extraction version
`layout-4.3.schema-3`, decision policy `decision-4.2`, with evaluation date
2026-12-28. The evaluator is additive; no application parser, alias, prompt,
validation, policy, original fixture or holdout file was modified.

The runtime receives only PDF bytes, upload types and legitimate contact inputs.
Expected field values and decisions are used only afterward by the evaluator.
Document-first previews were confirmed without manually supplying missing facts.
No expected vendor records were seeded. The ten scenarios ran in order against
one fresh isolated SQLite database. The demo application's database was untouched.

LLM and email were explicitly disabled, the request budget was zero, no local
environment file was loaded, and a socket-connect guard prohibited network access.
**Measured LLM calls: 0. No paid requests were made.**

```powershell
.\.vg\Scripts\python.exe -m evaluation.holdout --output benchmark_results/holdout-offline-new-run
```

Use a fresh output directory; the evaluator refuses to overwrite existing results.
The isolated database contains synthetic data and is ignored by Git. Detailed
per-field predictions, expected values, ambiguity, extraction strategy, issues,
failed rules, timing and cache results are in [results.json](results.json).

## Actual extraction results

| Measure | Result |
|---|---:|
| Primary PDFs | 30 |
| Correct content classification | 18/30 (60.0%) |
| Complete error-free extraction | 1/30 (3.3%) |
| Correct annotated fields, all statuses | 78/210 (37.1%) |
| Correct **present** fields | **54/185 (29.2%)** |
| Correct missing fields | 21/21 |
| Correct not-applicable markers | 3/3 |
| Correct ambiguous field | **0/1** |
| Non-null extracted annotated values | 58 |
| Correct among non-null values | 54/58 (93.1%) |
| Warm extraction cache hits | 1/30 |

Returning null for an unknown document can earn credit for a genuinely missing
annotation. Therefore the 37.1% aggregate must not be used without the 29.2%
present-field result and completeness figures. Not-applicable null credit likewise
does not prove that the marker was understood. The V03 replacement-glyph caveat
from the integrity review remains.

Scoring uses evaluator-only case/whitespace normalization, known Pvt./Ltd.
equivalence, enum underscore-to-space conversion and address punctuation removal.
It preserves leading zeros and does not use fuzzy matching. Strict raw equality
is also recorded separately. These are scoring conventions, not runtime fixes.

| Document type | Correct annotated fields |
|---|---:|
| GST | 27/90 |
| PAN | 9/30 |
| Bank | 42/90 |

### Incorrect non-null predictions

- V01 GST trade name: selected the synthetic watermark instead of the trade name.
- V01 GST address: truncated the multiline address.
- V08 bank branch: selected `:` instead of the branch name.
- V10 bank account: selected one account despite the expected ambiguity.

All 58 non-null outputs pass the evaluator's **narrow internal evidence contract**:
raw value occurs in the stored quote, a positive page reference exists, and
canonicalizing that raw value reproduces the output. This is **not independent
visual/page-evidence verification** and does not establish correct field association
or absence of competing evidence. The four errors above demonstrate the distinction.

## Actual workflow results

| Scenario | Dataset expectation | Actual | Important interpretation |
|---|---|---|---|
| V01 | APPROVED | PENDING | Extraction failures and out-of-scope GST |
| V02 | APPROVED | PENDING | Unknown document classifications; policy also excludes GST state and cash-credit account |
| V03 | APPROVED | PENDING | GST/bank extraction incomplete; PAN alone extracted completely |
| V04 | APPROVED | PENDING | Narrative/label extraction incomplete; out-of-scope GST |
| V05 | APPROVED | PENDING | Multipage extraction incomplete |
| V06 | APPROVED | PENDING | Extraction incomplete; additional account, registration and date-policy incompatibilities |
| V07 | APPROVED | PENDING | Extraction incomplete; bank account not recovered from distractors |
| V08 | PENDING | PENDING | Tax mismatch flags appear, but additional extraction/scope issues remain |
| V09 | PENDING | PENDING | **Intended shared-bank risk was not demonstrated** |
| V10 | PENDING | PENDING | **Ambiguity handling failed**; other failures kept it pending |

Raw status agreement is **3/10 (30%)**, not successful handling of three complete
business scenarios. V09 could not find an approved V01 master record; V10 remained
pending for other reasons despite selecting a bank account. Expected approvals are
also incompatible with current policy even under perfect extraction: all seven have
non-Telangana GSTINs. V02 is cash credit; V06 is overdraft, casual registration and
has issue date before validity start. No policy was relaxed to improve the score.

Persisted counts: **10 applications, 10 submitted versions, 10 verification runs,
10 in-app notifications, 0 approved master records**. No false approval occurred in
this ten-vendor run. This is not proof of general safety or ambiguity correctness.

## Robustness challenges — extraction only

The six challenges were processed separately and excluded from primary accuracy.
They were not combined with valid companion PDFs for complete onboarding decisions.

| Challenge | Observed behavior | Assessment |
|---|---|---|
| Scanned GST | Empty fields; SCANNED error | Correct unsupported-format detection; no OCR attempted |
| Encrypted PAN | Empty fields; INVALID_FILE encrypted error | Correct rejection of inaccessible input; password not passed to extraction |
| Incomplete bank | Account null, but IFSC and all other bank facts also missing | Partial: no reference-number substitution; insufficient extraction and UNCERTAIN rather than proved absence |
| Invalid GSTIN | Preserved printed `24AABCL7712E1ZW` | Preservation passes; complete business/checksum challenge not executed in this extraction-only pass |
| Conflicting PAN | Selected `AAECQ5521P`, failed to detect competing narrative PAN | **Failure**; selected one candidate rather than flagging conflict |
| Unrelated purchase order | Empty fields; unknown/mixed document type, UNCERTAIN | No invented compliance values; not specific wrong-type/vendor-replacement handling |

Do not turn this table into a single robustness pass rate: several checks are partial
and no complete challenge workflow decision was tested here.

## Measured local performance

- Sum of ten document-first workflow elapsed times: **1,944.12 ms**.
- Median per-vendor workflow elapsed time: **188.88 ms**.
- Sum of thirty cold document extraction timings: **541.31 ms**.
- Median cold document extraction time: **16.40 ms**.
- Sum of thirty warm extraction elapsed times: **732.51 ms**; **one cache hit**.

Only complete supported extraction is cached. The other 29 documents therefore
reprocess on the warm pass. Warm elapsed time was not faster in this small local
measurement. Per-document figures include routing/cache work; cold timings are
recorded within preview processing, warm timings around the entire route call plus
file read. They are not a controlled speedup comparison. These single-run local
measurements do not estimate production latency, paid tokens or model accuracy.

## Verification and interpretation

Three independent evaluator tests passed (normalization preserves identity/account
zeros, absent prediction does not pass a present-field test, offline network guard).
Ruff passed for both added Python files. No application code changed, so the existing
183-test baseline was not rerun as part of this benchmark-only addition.

The holdout does **not** support a claim of broad deterministic PDF generalization.
Principal gaps are unfamiliar labels/classification, bank names supplied as headings,
multiline/layout association, unsupported date representations and narrative competing
candidates. A future live semantic pass may help some missing/ambiguous-context fields,
but unknown document classification currently exits before fallback, and some invalid
source-value paths are not routed to the model. Do not assume enabling Groq solves
these results.

Next step: review the policy-incompatible expectations and scoring caveats first.
Any bounded live-provider run, parser improvements or policy changes should be a
separately authorized task. Tuning against these documents would convert them from
holdout evidence into development/regression data; reserve another unseen set for
subsequent generalization measurement. No code tuning, live API run or push was done.
