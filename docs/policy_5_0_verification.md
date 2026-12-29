# Policy 5.0 — milestone verification

## Actual checks

| Check | Result |
|---|---|
| Full pytest suite with statement coverage | **295 passed**, 5 dependency deprecation warnings, **59.80 seconds** |
| Statement coverage | **92%**, 2,615 statements / 204 missed |
| Policy regression cases added | **79** |
| Ruff | All checks passed |
| Original fixture integrity | PASS: 13 PDFs, 15 pages, four GSTIN checksums, evidence/watermarks/hashes/five case contracts |
| Revised ideal-policy expectation agreement | **10/10**, exactly **5 controlled approved master records** |
| Live pilot | **3/8 actual attempts**, early stop after two HTTP 400s; no full benchmark |
| Pilot known returned usage | **1,126 input / 1,040 output tokens** from one received response |
| Pilot known-usage cost subtotal | **$0.00056582**; total billed cost unknown for two failed attempts |
| Pilot estimated cost/reservation guard | **$0.00493334**, below authorized $0.03 |

The five warnings are existing PyMuPDF/SWIG dependency deprecations. These are
actual executions, not projected test counts or mocked live results. Mock clients
remain confined to automated tests. The three live attempts are recorded once in
the pilot request ledger; overlapping observation JSON files must not be summed.

## Coverage highlights

All 37 supported jurisdiction entries and eight unsupported/out-of-scope codes;
separate structure/checksum/corporate-PAN outcomes; Current/Cash Credit/Overdraft/
Savings eligibility; Regular/Casual/Composition registration; permitted issue-before-
start and retained incorporation/future/expiry chronology; harmless versus material
address differences; correspondence-address independence; actual PDF workflows that
cannot autoapprove unsupported bank/registration categories or demand reupload for
category alone; isolated oracle evaluation forbidden from calling extraction/provider;
sanitized HTTP 400 diagnostics. Existing M1–M4 tests remain passing.

## Interpretation and limits

The five oracle approvals isolate business rules using ideal annotated evidence.
They are **not five actual PDF onboarding approvals**. Original dataset decisions,
old measured extraction results, archived-policy counterfactuals and revised expected/
actual policy-only outcomes have separate columns in the comparison CSV.

The pilot did **not** successfully validate live document classification or complete
semantic extraction. Two selected documents were not run after early stop; targeted
field extraction and multi-field BANK extraction remain unmeasured in this pilot.
Partial source pages were reused, but no accepted fields were recovered. No live
complete-cache reuse or live ambiguity-detection success is claimed. See
[the policy catalogue and full pilot report](policy_5_0.md).

No ground-truth label changes, old benchmark replacement, deployment, model switch,
prompt relaxation or Git push. Original validators are archived and current business
policy is versioned independently as `decision-5.0`.
