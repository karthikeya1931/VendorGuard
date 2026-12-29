# Remaining failure diagnosis and controlled model comparison

Status: offline changes and testing only. No new live inference or model-list API calls. Production model configuration is unchanged; decision-5.0, business controls, source data and original benchmark outputs remain unchanged. Claude documents are development data, not independent holdout data.

## 1. Source/context investigation

Complete original extracted text, sorted text, every page's layout block coordinates, SHA-256 fingerprints and exact saved request contexts are preserved in [source_context_audit.json](../benchmark_results/semantic-3-3-offline/source_context_audit.json). Original PDFs were inspected page by page through text and geometry; page-1 renders were also visually inspected. The audit is derived from original PDFs, not ground-truth answers.

### V05 GST

Original layout: page 1 has a bold heading at approximately x40/y58, conditions underneath, a small top-right document reference, diagonal synthetic watermark and repeated header/footer. Page 2 contains paired registration and legal/trade-name rows. Page 3 has vertically stacked business address, registration category, effectiveness and generation dates. This is a multipage annexure, not a simple page-1 GST-labelled certificate.

Exact original evidence:

- Page 1: **Annexure to Registration Certificate**.
- Page 1: **Particulars of the registrant follow on the subsequent pages of this certificate.**
- Page 2: **Registration No.** followed on the next line by **29AAFCN8013K1Z6**.
- Page 2: **Name (Legal)** and **Name (Trade)** with corresponding identity values.
- Page 3: **Nature of Registration** / **Regular**.
- Page 3: **Liable with effect from** / **1st July 2017**.
- Page 3: **Certificate generated on** / **14th May 2021**.

All of these headings/statements/values were present in the exact request_2.json context from the final live validation. No class-discriminating heading was omitted by the selector. The PDF's content fits within the context cap; extraction/layout reconstruction reordered some watermark/footer text but retained the substantive evidence. There is no explicit full ?Goods and Services Tax? heading; the letters GST occur in a reference. That reference alone is not proof.

The original document has sufficient *combined* evidence of a GST registration certificate for this synthetic prototype: registration-certificate purpose plus a labelled GST-shaped registration identity and coherent registration details. Identifier structure is only classification support here, not proof of validity; downstream checksum, PAN consistency and business rules still run.

Confirmed immediate failure: the classifier received the richer evidence but selected only **Registration No.\n29AAFCN8013K1Z6** on page 2. The local validator correctly rejected that isolated identity quote. Earlier combined generation selected only **Doc Ref NBI/GST/000017**, also insufficient. Neither was fabricated text nor a wrong page. Single-quotation output could not express distributed purpose and identity well. Why the model selected inferior evidence is unknown; prompt salience, capacity and sampling variability are hypotheses, not established causes. Multiple quotations improve representational capacity; live reliability improvement is not yet measured.

### B1 narrative bank

Original page 1 is a letter with a bank/branch header, dated reference, ?To Whom It May Concern?, and paragraphs. The account-type evidence is in the first body paragraph, approximately x46?534/y209?243:

> This letter records the fictional banking particulars of BRAMBLEARC DEMO MOTORS PVT LTD,
> who maintains a current account at our Secunderabad Demo Branch.

The exact second line explicitly establishes Current account status. It is neither an inference from transaction usage nor ambiguous/absent banking information. The exact saved request_3.json includes that entire paragraph. The model extracted account-holder evidence from the first line but returned account_type null despite receiving the next line. This is a confirmed present-field extraction miss. Returning null protected against a false approval, but was not correct uncertainty about this particular source.

An offline grounding test verifies that the original narrative phrase with value **current** is accepted and canonicalized using the existing pipeline. A bare account number cannot establish Current. No rule or account-category eligibility policy was changed. The precise reason for the model's null cannot be recovered from its output; no chain-of-thought is assumed or reconstructed.

## 2. Minimal changes

No context selector change: no omission defect was found in these two requests.

- [semantic_protocol.py](../vendorguard/semantic_protocol.py): dedicated classification response now allows zero to four strict page/quote objects. Supported classes require usable evidence; unresolved classes can return none. A local Pydantic cardinality check rejects more than four. Prompt requests independent exact quotations, including cross-page purpose/identity evidence. Added a concise account_type definition explaining explicit narrative category statements without vendor-specific conditions.
- [document_ai.py](../vendorguard/document_ai.py): every supplied quotation is independently checked against its original page before accepting classification. Invalid extra evidence fails the response rather than being silently discarded. UNKNOWN/AMBIGUOUS stay unresolved; no extraction follows unresolved classification.
- [evidence.py](../vendorguard/evidence.py): maximum four quotations, each nonempty, at most 600 characters and contiguous on its referenced original page. GST can be established by jointly grounded registration-certificate purpose plus labelled GST-shaped registration identity. Bare GSTIN/registration identifiers and reference-only quotations remain insufficient. This is an evidence-combination mechanism, not a vendor-specific rule or relaxation of business compliance requirements.
- [semantic.py](../vendorguard/semantic.py) and [router.py](../vendorguard/router.py): semantic-3.3 / layout-5.3.schema-7 invalidate incompatible extraction caches. No decision cache, orchestration or automatic model switch was added.
- Mock classifier responses in existing architecture tests now use the bounded evidence list. New tests cover distributed evidence, fabricated or wrong-page extra quotations, excessive quote count, identifier-only rejection, and the exact B1 narrative versus unsupported inference.

The existing single-quote legacy DocumentReply model is retained for backward-facing tests/tools, but the active dedicated classifier uses ClassificationReply. No new framework or dependency was introduced.

## 3. Offline verification

Final full suite: **336 passed, 5 preexisting warnings, 50.82 seconds, 93% statement coverage**. Full-suite output: [pytest.txt](../benchmark_results/semantic-3-3-offline/pytest.txt). Focused protocol/architecture check: **67 passed**. Ruff passed. Original fixture verifier passed: **13 PDFs / 15 pages, four GSTIN checksums and five case contracts**. All **22** recorded original benchmark fingerprints remain unchanged. Five preexisting PyMuPDF SWIG deprecation warnings persist.

These tests prove local contract behavior, not that either live model will select adequate quotations or extract every mandatory field. No new live metrics exist for semantic-3.3.

## 4. Current documented model options

Documentation checked during this review:

| Model | Standard input / million tokens | Output / million tokens | Protocol |
|---|---:|---:|---|
| openai/gpt-oss-20b | $0.17 | $0.36 | Strict JSON-schema output supported |
| openai/gpt-oss-120b | $0.33 | $0.71 | Strict JSON-schema output supported |

Both are currently publicly listed, text-in/text-out, with documented 131,072-token context and 65,536-token output ceilings. Those provider ceilings will NOT be used as diagnostic budgets. Both support the required reasoning-effort control; the same low setting and suppressed returned reasoning will be used. More parameters are not evidence of better extraction on this task.

Primary references: [20B model/pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b), [120B model/pricing](https://console.groq.com/docs/model/openai/gpt-oss-120b), [strict-output support](https://console.groq.com/docs/structured-outputs), [rate limits](https://console.groq.com/docs/rate-limits).

The public rate table currently lists both at **10 RPM, 100 RPD, 8,000 TPM, 200,000 TPD** in the displayed plan table; exact organization limits can differ. Prior 20B response headers independently reported 100 request/day and 8,000 token/minute ceilings. Importantly, x-ratelimit-limit-requests/reset-requests describe DAILY request limits, not RPM. A long daily reset header does not itself mean an active throttle when requests remain available. No 120B account-specific headers or account permission check have been obtained. Public availability/protocol compatibility are confirmed; account entitlement and remaining quota remain unverified until an approved preflight. No credential or private console contents were exposed.

## 5. Proposed controlled comparison ? NOT EXECUTED

Maximum **16 actual paid attempts total, including retries**, maximum **eight per model**, maximum **$0.10 estimated** cumulative expenditure. No automatic model switching. Benchmark-only explicit model configurations; production .env remains untouched. After approval, perform a read-only model-entitlement preflight if available and respect actual returned rate limits. Stop rather than substitute if 120B is unavailable.

### Fixed selection and request schedule

Same original bytes, source parsing, page references, semantic-3.3 prompt text, output schema, local validators, decision-5.0 and reference date (2026-12-26) for both models. No ground truth or form input enters extraction. Ground truth is consumed only by the separate scorer. New isolated cold-cache databases, one per model; optional warm passes are separate and cannot inflate cold scores.

1. **V05 GST:** dedicated classification on all selected original pages. One request per model. Score correct type AND accepted joint purpose/identity evidence. No bypass using expected slot. This comparison task does not force extraction after an unresolved class.
2. **B1 narrative bank:** same deterministic baseline and unresolved mandatory field set, document-specific bank extraction. One request per model. Score account_type separately and every requested mandatory field. Already established deterministic facts remain fixed.
3. **V04 bank:** targeted bank_name from the same original context and one-field schema. One request per model. Score source quote, role and value, not merely valid JSON.
4. **V03 bank (multiple missing fields):** same deterministic baseline; if uncertain, one dedicated classification request followed by at most one document-specific extraction request only after class evidence validates. Maximum two requests per model. Failure to classify counts as unresolved required fields, not exclusion from the denominator.

Expected cold request count: **up to five per model / ten total**. Six remaining attempts are reserved only for bounded eligible transient retries, not repeated prompting after a semantic failure. At most one transient retry per operation, never exceeding eight per model or sixteen global. No retry of a business/evidence failure. If a case is blocked by classification, dependent extraction is NOT RUN and its missing mandatory fields remain failures in the case-level completeness metric. Do not use spare attempts for ad hoc tuning or reruns.

Process fixed case order for each model, alternating explicit model runs at case boundaries where practical; save byte hashes of messages/schema to prove that only model selection differs. For V03, dependent extraction follows only a validated class. Distinguish this conditional route from the fixed-payload comparison for the other three tasks. No tuning after viewing one model's answer. This is a small development comparison, not an independent holdout or statistically powered superiority study.

### Budget and rate controls

Cap serialized request body at **16,000 UTF-8 bytes** (plus a 256-token planning allowance), completion budget at **2,400** per request (classification 900; targeted 1,800), same limits for both models. Reject rather than silently truncate an oversized comparison request. With all sixteen attempts at those conservative planning maxima, eight per model:

- 20B: 8 ? ((16,256 ? $0.17 + 2,400 ? $0.36) / 1M) = **$0.02902016**.
- 120B: 8 ? ((16,256 ? $0.33 + 2,400 ? $0.71) / 1M) = **$0.05654784**.
- Total planning upper envelope: **$0.085568**, below the proposed $0.10 cap.

UTF-8 bytes are a conservative planning proxy, not actual token usage. Enforce both global attempt count and cumulative reservations before requests. Use returned billed token counts where available, include reasoning tokens within completion tokens rather than double-counting, do not assume cached-input discounts, and mark missing usage/cost unavailable. $0.10 is an estimated execution guard, not a provider billing guarantee for unreported failed-call usage.

Sequential execution, at least six-second request spacing and a rolling token allowance below 8,000 TPM, adjusted downward to actual organization headers. Respect Retry-After and token resets; a token-limited operation may be deferred rather than blocking a long time. Stop exhausted daily quotas and repeated schema-generation failures. Preserve successful extraction/cache evidence if execution stops. Record skipped cases explicitly. No concurrency or hidden retry layer.

### Evaluation and model choice

Report per case and per model: detected class, class correctness, classification evidence acceptance; correct present fields / identical present-field denominator; mandatory completeness; accepted versus rejected source claims; unsupported non-null claims including incorrect semantic roles; conflict detection and any incorrectly accepted conflicting values; provider errors/retries; returned input/output and reasoning-token counters; HTTP latency and full task latency including pacing/local processing; cache state; and cost using the model's actual standard rates.

V04 has only its requested field in the targeted denominator, not an invented full-document success. B1 and V03 get explicit document completeness checks. V05 classification-only task is not a present-field extraction score. Every unrequested field remains outside extraction denominators, but every unexpected returned claim is an unsupported-schema failure. Nulls for present mandatory facts count as extraction misses; appropriate nulls for absent/ambiguous evidence are scored separately. Classification failure is never hidden by excluding dependent cases. Mandatory compliance and source validation are unchanged.

Model choice must prioritize correct grounded fields, mandatory completeness, conflict safety and actual complete-document success, then latency/cost. JSON validity alone cannot win. A tie or mixed results supports retaining 20B and reporting uncertainty, not an unproven upgrade or automatic orchestration.

## Stop point

No comparison inference requests have been sent. No new model has been enabled in production. Approval is required before the 16-attempt / $0.10 comparison. Remaining uncertainty is live model quotation selection and narrative extraction reliability, not demonstrated source absence or context omission.
