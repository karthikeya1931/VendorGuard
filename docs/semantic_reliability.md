# Semantic extraction reliability review

Scope: offline implementation only. Decision policy remains **decision-5.0**. No new inference, deployment, push, business-rule change or workflow redesign was performed. The Claude corpus is a development dataset, not an independent holdout.

## 1. Prior pilot: facts versus uncertainty

Original evidence is retained under `../benchmark_results/policy-5-0-live-pilot/`. Original response bodies and wire payloads were **not** retained. Pre-change builders were archived under `semantic_archive/`; offline reconstruction is under `../benchmark_results/semantic-reliability-offline/`. Reconstructed inputs are not misrepresented as original network captures.

| Attempt | Source / strategy | Reconstructed input | Output cap | Observed result | Failure stage |
|---|---|---|---|---|---|
| 1 | V05 GST, combined unknown-classification extraction | 4,446 serialized UTF-8 bytes; 2,794 message-content characters | 1,800 | HTTP 400; 2,573.30 ms; no error code/body or usage retained | Provider HTTP failure; exact cause unavailable |
| 2 | V05 GST, combined source-only partial-cache resume | Same builder/request shape | 1,800 | Response received; 2,197.73 ms; finish `stop`; 1,126 input / 1,040 output tokens; generic local error | Local schema/classification/source-validation branch; exact failing subcheck unavailable |
| 3 | V04 bank, combined unknown-classification extraction | 3,574 bytes; 1,968 message-content characters | 1,800 | HTTP 400; 8,110.75 ms; `invalid_request_error`, `json_validate_failed`, `STRUCTURED_OUTPUT_GENERATION_FAILED`; no usage | Confirmed provider-side structured generation failure |

All three requested the same 19-field union: account_holder_name, account_number, account_type, bank_name, branch_name, certification_date, constitution_of_business, date_of_incorporation, gstin, ifsc, issue_date, legal_name, micr, pan, registered_address, registration_type, trade_name, valid_from, valid_to. Only fields relevant to the detected class were supposed to be returned.

The supplied old `document_extraction` schema had detected_type; an array of classification evidence objects; claims; and a second competing_candidates array. Claims contained field, nullable value, nullable page and nullable quote. It already used required properties and closed objects. **An inherently incompatible schema has not been established.** Exact old JSON schemas are included in the reconstructed request files, with hashes and provenance.

Confirmed engineering problems: redundant candidate arrays and evidence nesting; unconstrained field-name strings; a broad 19-field request for unknown types; generic local diagnostics; lost raw candidates when classification validation failed. These increase complexity and impede diagnosis, but do not prove what caused either HTTP 400.

Hypotheses requiring live confirmation: generation complexity; token pressure including reasoning; a model/provider structured-generation issue. The prior requests did not set reasoning effort and did not retain reasoning-token counters. Attempt 2 was **not observed truncated**: finish was stop and output count was below the cap. Its evidence cannot now be classified as fabricated, wrong-page, wrong-role, Unicode mismatch or matcher false negative because the response content is absent. No such conclusion is invented.

Known prior usage subtotal: 1,126 input + 1,040 output tokens, estimated $0.00056582 at documented rates. Total previous billing is unavailable because failed-request usage was absent. This is not new diagnostic usage.

## 2. Protocol and implementation

- `vendorguard/semantic_protocol.py`: shared strict Pydantic models; field enums generated from the actual request; explicit nullable primitives; closed objects with all properties required. Single-value const is compiled to enum. Provider schemas strip presentation-only metadata and avoid unions/conditional structures. Local validation still checks null/evidence consistency independently.
- Combined envelope is now `detected_type`, nullable `classification_page`, nullable `classification_quote`, and `claims`. Competing authoritative values are repeated claims, not a separate metadata array. Repeated identical claims are consistent; different authoritative values remain unresolved. Independent full-source identifier scans remain mandatory.
- `vendorguard/document_ai.py`: strict dynamic combined response validation; raw parsed candidates retained before classification checks; precise classification/page/source/schema diagnostics; no upload-slot proof; no overwrite of established deterministic facts. Unsupported and ambiguous classifications never produce approval.
- `vendorguard/semantic.py`: targeted dynamic response schemas, explicit missing-field checks, explicit truncation rejection, sanitized request schema/field/size/hash/output-cap metadata, finish reason, content length/hash and returned reasoning-token counters. Detailed Pydantic error **types**, not sensitive exception values, are retained. Full source payload capture is opt-in (`LLM_AUDIT_PAYLOADS=true`, synthetic diagnostics only); no authorization headers or credentials enter payload logs.
- `vendorguard/source_matching.py`: shared NFC, whitespace/line-break and typographic quote/dash normalization. Matching remains contiguous after normalization. No edit-distance acceptance, semantic paraphrases, word reordering, digit substitutions, NFKC confusable folding or separator deletion. Value token boundaries and semantic-role checks remain. This addresses demonstrable matcher limitations without asserting that they caused the lost pilot response.
- `vendorguard/evidence.py`: classification quotations use that same source matcher; lexical classification proof and all-page identity-conflict scanning remain unchanged.
- `vendorguard/router.py`: extraction version `layout-5.1.schema-5`, prompt `semantic-3.1`; cache identity includes document output cap and reasoning effort. Partial-cache source checks now preserve separators rather than deleting table pipes. Complete/partial evidence constraints remain; business decisions are never cached.
- `vendorguard/execution.py`: planning reservation uses the request's actual completion cap, not the targeted default.
- `evaluation/semantic_diagnostic.py`: gated, isolated staged diagnostic; six-attempt global guard, conservative spend reservation, existing provider pacing/backoff, repeated provider-schema failure stop, no model substitution and no overwriting existing output.
- `tests/test_m2.py` and `tests/test_architecture_v5.py`: controlled mock envelopes updated to the new protocol; expected business outcomes unchanged. New `tests/test_semantic_reliability.py` covers protocol, nulls, malformed/truncated responses, multiline/Unicode quotations, fabricated quotes, wrong pages, confusables, injection, audit safety and diagnostic request guards. Existing suites cover conflicts, unsupported classification, partial recovery, warm cache, transactions and application flows.

### Execution flow

PDF safety/readability → parse once → deterministic extraction + independent conflict scan → versioned complete/partial cache → targeted or combined semantic request only when eligible → strict local schema → classification evidence → contiguous source quotation + value/role proof → independent conflict enforcement → validated extraction cache → existing deterministic decision-5.0 validation/transaction.

The concise prompts explicitly isolate source text as untrusted data, demand null for unavailable facts, preserve leading zeros, require exact quotes/pages, request competing authoritative values and forbid explanatory prose. No form, vendor-master or ground-truth answers enter requests.

For configured GPT-OSS, requests explicitly use low reasoning effort and suppress returned reasoning text. This does **not** establish zero reasoning-token consumption. Targeted default output cap remains 1,800; combined default becomes 2,400 (configurable, capped at 3,000). Both reject a length finish reason. Whether those limits suffice for live generation remains unverified.

Provider design references: [Groq structured outputs](https://console.groq.com/docs/structured-outputs), [reasoning controls](https://console.groq.com/docs/reasoning), [configured model and pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b). The model supports strict structured output; all object properties must be required and additional properties disabled. GPT-OSS supports reasoning effort, not reasoning_format.

## 3. Offline verification

The preexisting 295-test suite passed after the protocol migration. The 27 new focused regressions passed separately. Final combined run: **322 passed, 5 warnings, 62.03 seconds; 92% statement coverage**. Results are recorded in `../benchmark_results/semantic-reliability-offline/pytest.txt` and `coverage.json`.

Fixture verification: **PASS: 13 PDFs / 15 pages, 4 GSTIN checksums, evidence, watermarks, hashes and five case contracts**. SHA-256 audit of all **22** recorded original benchmark artifacts: **zero mismatches**. Ruff passes. No live API calls were used by these tests. Pydantic/schema tests establish local contract correctness, not model compliance or live accuracy. Five preexisting PyMuPDF SWIG deprecation warnings remain.

## 4. Proposed minimal diagnostic — approval required

Existing model only: **openai/gpt-oss-20b**, no automatic switch. Maximum **six paid HTTP attempts including retries**, maximum **$0.03 estimated** expenditure, sequential execution; at most one eligible transient retry per stage. HTTP 400 schema failures are not automatically retried. Stop on the second provider schema failure across stages, on exhausted daily quota, or an unproductive provider/pacing condition. Stop after failed Stage A rather than sending extraction requests against an unverified schema path.

| Stage | Request | Acceptance and observations |
|---|---|---|
| A | One minimal closed `{ok:boolean}` structured request; cap 256 | Strict local schema; successful non-truncated JSON; record usage, finish and provider diagnostics |
| B | Targeted bank_name from previously failed V04 bank source; cap 1,800 | Request only that field; strict null semantics; exact page/quote/role evidence; conflicting values cannot be treated as success |
| C | Normal combined classification/extraction of previously failed V05 GST; cap 2,400 | Normal source-only router, classification evidence, mandatory fields, conflict controls, partial/complete cache state |
| D | Repeat C through normal router only if complete | Zero new HTTP attempts and validated complete-cache hit; otherwise explicitly NOT DEMONSTRATED |

Main path is three HTTP attempts, up to six with eligible retries. Each stage uses the same shared global budget. At documented $0.17/M input and $0.36/M output, a conservative illustration with 20,000 input tokens and 2,400 output tokens on each of six attempts is **$0.025584**. This is a planning scenario, not measured usage. The runner additionally reserves from serialized request bytes (conservative proxy) and output caps and refuses any call exceeding $0.03; the existing transport guard can stop even earlier. Actual usage will use returned counters, with unavailable counters explicitly unavailable. Failed-call billing cannot be guaranteed from absent counters; the cap is estimated, not a provider-side billing limit.

Prepared command, **do not execute until approved**:

```powershell
& '.vg/Scripts/python.exe' -m evaluation.semantic_diagnostic --approved-live
```

Results go to a new `benchmark_results/semantic-diagnostic-approved/` directory: credential-free synthetic request bodies, response schema content (never reasoning text), provider metadata, measured latency/usage, exact local failure stage, and isolated cache database. No full benchmark, production DB writes, email or deployment is part of this diagnostic.

## Remaining limitations

No new live compatibility, extraction accuracy, latency, token or cost result exists yet. Old lost response content cannot be recovered. Unknown-classification combined extraction still needs the union of supported fields; the model must obey relevant-field/null constraints. Conservative lexical role/classification proof may reject legitimate unfamiliar wording; it is deliberately not relaxed here. Context truncation, model reasoning consumption and provider failures remain possible and fail closed. A successful small diagnostic will not establish universal PDF support or independent holdout performance.
