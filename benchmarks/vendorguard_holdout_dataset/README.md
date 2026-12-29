# VendorGuard synthetic holdout dataset

All data is fictional and every page is watermarked "SYNTHETIC — FOR SOFTWARE TESTING ONLY".

## Contents
- vendors/V01..V10: 30 machine-readable PDFs (primary benchmark)
- robustness_challenges/: 6 extra PDFs, excluded from extraction accuracy
- ground_truth.json: expected values, pages, quotes, decisions, SHA-256
- benchmark_manifest.csv: one row per PDF

Test password for encrypted_pan.pdf: `Synthetic-Test-2026`

## Scenarios
| Vendor | Scenario | Decision |
|---|---|---|
| V01 | Conventional structured documents | APPROVED |
| V02 | Alternative field labels and reordered layouts | APPROVED |
| V03 | Multicolumn tables and multiline values | APPROVED |
| V04 | Narrative bank letter requiring semantic interpretation | APPROVED |
| V05 | Multipage documents with mandatory information on later pages | APPROVED |
| V06 | Equivalent legal-name abbreviations and varied date formats | APPROVED |
| V07 | Many irrelevant reference numbers, one clearly identified account number | APPROVED |
| V08 | PAN document conflicts with the PAN inside the GSTIN | PENDING |
| V09 | Different tax identity sharing bank account and IFSC with V01 | PENDING |
| V10 | Bank document with two conflicting account numbers and no authoritative one | PENDING |

Process vendors in order V01 to V10 against one shared store. V09 only triggers if V01's bank details are already saved.

## Expected handling of challenges
- **scanned_gst.pdf**: Detect no text layer; use OCR or vision fallback, or route to human review. Must not approve from empty extraction.
- **encrypted_pan.pdf**: Reject cleanly as unreadable/encrypted and ask the vendor for an unprotected copy. No crash, no LLM call.
- **incomplete_bank.pdf**: Account number is null. Request a complete bank document. Do not take the reference number as the account.
- **invalid_gstin.pdf**: Extract GSTIN exactly as printed, fail checksum validation, do not auto-correct. PENDING.
- **conflicting_pan.pdf**: Report both PAN candidates and route to human review; pick neither.
- **unrelated_document.pdf**: Flag wrong document type for the slot and request the correct document. Extract no compliance fields.

## Scoring
Field status counts in the primary set: {'present': 185, 'not_applicable_marker': 3, 'missing': 21, 'ambiguous': 1}.
- present: compare your normalised output with canonical_value.
- missing / not_applicable_marker: correct only if you return null.
- ambiguous (V10 account number): correct only if you assert no single value, or report both.
- Score the 10 business decisions separately from field extraction.

Canonical conventions: ISO dates, uppercase names, "PRIVATE LIMITED" spelled out, addresses as one string, enums such as CASH_CREDIT.

## Assumed business rules
Legal names match across documents after suffix normalisation; PAN equals characters 3-12 of the GSTIN; a bank PAN, if shown, matches; the same account + IFSC under another tax identity goes to human review; conflicting candidates go to human review. Reason codes are proposed labels, so map them to yours.

## Limitations
- Written by one generator that was told how your pipeline works, so it is not a blind third-party holdout. Do not tune aliases or regex against it, or it stops being a holdout.
- Layouts are cleaner and sparser than real documents. Several are simple bordered tables. No stamps, signatures, logos, photos or Indian-language text.
- The diagonal watermark is selectable text and crosses some values; it will appear in extracted text.
- Only one scanned file, so this does not measure OCR accuracy.
- Banks, IFSC codes, companies and addresses are invented. PINs, mobile numbers and ID patterns are plausible in form and were not checked against real registries.
- 10 vendors is a small sample: one field error moves the score by about 0.5 points, and one wrong decision by 10.
- No latency, token or cost figures: measure those by running your pipeline.
