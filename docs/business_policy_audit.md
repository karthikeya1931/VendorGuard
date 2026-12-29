# Business-policy compatibility audit — proposals, not implemented changes

No final decision, mandatory-rule catalogue, master-screening rule, company scope,
contact validation policy or ground-truth label was changed in the architecture work.
Improved date **parsing** is not a change to date **chronology requirements**.

## Seven expected approvals

| Case | Rule ID | Existing requirement | Dataset/PDF evidence and assumption | Classification / proposed response |
|---|---|---|---|---|
| V01 | GSTIN | Prefix 36 plus structure/checksum | 33AAKCK4182M1Z5; expects a Tamil Nadu company to approve | Prototype scope restriction, not parser error. Nationwide benchmark assumption conflicts. Review state allowlist separately. |
| V02 | GSTIN; account_type | State 36; current account | 27AAHCB7351Q1Z1; CASH_CREDIT | State restriction plus conservative account-category assumption. Not a reason to fabricate Current. Business owner must approve supported account categories. |
| V03 | GSTIN | State 36 | 19ABDCS2904H1ZD | State-scope mismatch; three-column extraction issues are separate parser concerns. |
| V04 | GSTIN | State 36 | 08AAJCA6620F1ZT | State-scope mismatch; narrative/label extraction issues are separate. |
| V05 | GSTIN | State 36 | 29AAFCN8013K1Z6 | State-scope mismatch; multipage extraction is separately evaluated. |
| V06 | GSTIN; account_type; REGISTRATION; issue_date | State 36; current; regular; issue date >= validity start | 23AAECV5097R1ZJ; OVERDRAFT; CASUAL_TAXABLE_PERSON; issue 2023-03-22, start 2023-04-01, expiry 2028-03-31 | Multiple incompatible assumptions. Issuance before a future validity start is not inherently impossible; existing sequencing may be unnecessarily restrictive. Casual registration/overdraft are unsupported product-scope categories, not evidence of fraud. Requires policy approval. |
| V07 | GSTIN | State 36 | 30AAGCK3348B1Z4 | State-scope mismatch; distracting numeric references are an extraction concern. |

All ten primary GSTINs independently passed checksum calculation in the integrity
review. Their prefixes do not become invalid checksums merely because this prototype
supports only 36. Runtime `GSTIN` combines state, structure and checksum: its FAIL
alone cannot identify which subcondition failed. V08/V10 also have non-36 prefixes;
V09 has 36 but its approved-V01 dependency was not established.

## Origin and interpretation of restrictions

The [master specification](../VENDORGUARD_CODEX_PROMPT.md) calls for supported-state
validation from a documented reference list, and acceptance of existing Regular /
Current fixtures with explicit assumptions for other categories. The legacy
[rule document](rules.md) states **36 only (fixture verifier scope)**, private limited,
Regular and Current only. Consequently the hard-coded state gate is a documented
prototype assumption, **not a demonstrated universal compliance requirement**.
It may be unnecessarily narrow for a nationwide product, but broadening it materially
changes approval eligibility and has deliberately not been implemented here.

The dataset is not thereby defective: it assumes broader onboarding coverage.
It is incompatible with this frozen policy configuration. Do not change expected
labels to conceal this, and do not count every expected approval as a parser defect.

## Other areas reviewed

| Area | Current behavior | Audit finding / proposal |
|---|---|---|
| Mandatory PDFs and identity | Three readable correctly typed PDFs; mandatory supported facts; exact PAN/GST/bank consistency | Preserve. Neither model confidence nor confirmation can waive contradictory evidence. |
| Optional fields | Bank PAN, MICR and certification date; GST expiry; trade name where absent | Existing parser `required()` already excludes these. An absent optional bank PAN in seven development vendors is **not** a reason for rejection. Supplied invalid/ambiguous evidence still must not be silently accepted. |
| Names | Case, punctuation and Pvt/Ltd normalization; identifiers checked independently; fuzzy match advisory | Preserve meaningful words/suffixes. Multiline names and weak association were extraction defects, addressed without fuzzy approval. |
| Addresses | Conservative case/whitespace comparison, vendor declaration separated from document evidence | Line reconstruction improved; no blanket fuzzy address pass introduced. Consider a separately reviewed canonical address policy, not removal of address checks. |
| Company types | Private Limited Company only | All primary development vendors are within this company type. Do not invent LLP/public/sole-proprietor support. Any expansion requires different identity rules and approval. |
| Date formats | ISO canonical dates after extraction | Explicit full-month, ordinal and month-first textual formats now normalize. Invalid dates/two-digit years remain unsupported. Indian numeric dates remain day-first. This is extraction normalization, not relaxed validity. |
| Date relationships | No future issue/start/incorporation; incorporation <= GST start; applicable expiry not past or before start/issue | Keep current rules. Propose review of issue-before-start and future-start assumptions; these are domain-policy questions, not normalization fixes. V06 remains ineligible under frozen rules. |
| Contact information | Portal requires contact person, email, configured Indian mobile and category; correspondence optional | Development contacts map to these inputs. Ordinary syntax mistakes are corrected before finalization, not REJECTED. Legacy direct API phone policy remains for compatibility. No email-deliverability claim. |
| Banking categories | Current only; digit-string account and IFSC structure | Account length is demo configuration, not a claim about all Indian banks. Review Cash Credit/Overdraft eligibility separately; do not coerce to Current. |
| Shared accounts | Same full account+IFSC across differing identities -> high-risk review | Preserve. Independent component check previously passed; primary V09 still requires an actually approved predecessor. |

## Approval required before material policy changes

1. Define geographic onboarding scope and an explicit supported-state reference.
2. Define eligible registration/account categories and evidence requirements.
3. Decide whether issue-before-validity-start is permitted and when future-start
   documents are acceptable; preserve explicit expiry safeguards.
4. Agree address canonicalization and rules for material discrepancies.

None is implemented. No real registry, sanctions, bank ownership or legal eligibility
verification is added. The fictional synthetic demonstration remains the scope.
