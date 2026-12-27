# Milestone 2: extraction and replay

A document type owns a closed set of nullable string keys. Add lowercase label
synonyms to [aliases.json](../vendorguard/aliases.json) and restart Streamlit.
Do not add company names. The mapping is included in the cache key.

One MuPDF text page supplies both text blocks and line coordinates. Reconstruct
same-row pairs, aligned header/value columns and adjacent labels before applying
identifier patterns. Table separators in the reconstructed text represent layout,
not literal PDF characters. Repeated equal values corroborate a fact; conflicting
labelled values remain pending. Each run snapshot stores raw values, page numbers,
quotes, strategies, initial ambiguity, provider attempts, token usage when supplied,
and timing. Cache hits retain origin but zero current calls, not estimated spend.
The cache is local to the synthetic SQLite DB and has the same retention as its
audit snapshots. Change VERSION when extractor/schema semantics change and PROMPT
for prompt changes. Decisions, current-date checks and SQL screening always rerun.

## Optional live test (synthetic documents only)
No API is enabled by default. The Streamlit entry point loads the repository-root
`.env` and accepts either GROQ_API_KEY or LLM_API_KEY. The latter takes priority.
If your key is already there, skip the secret prompt below. Restart the app after
changing settings. After authorizing a provider call, set the following
in a new PowerShell terminal. The key prompt avoids shell history. This sends
bounded synthetic document excerpts to Groq, never the form or database.
Use only a model supporting [strict structured output](https://console.groq.com/docs/structured-outputs).

```powershell
$env:LLM_ENABLED='true'
$env:LLM_PROVIDER='groq'
$env:LLM_MODEL='openai/gpt-oss-20b'
$env:LLM_API_KEY=[Net.NetworkCredential]::new('',(Read-Host 'Groq API key' -AsSecureString)).Password
$env:DB_PATH="data/semantic-$([guid]::NewGuid()).db"
.\.vg\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503
```

Default limits: LLM_TIMEOUT_SECONDS=12 per network operation, LLM_MAX_RETRIES=1
(transient failures only), LLM_MAX_CALLS=3 attempts per application,
LLM_MAX_INPUT_CHARS=8000 document characters, LLM_MAX_OUTPUT_TOKENS=1800.
Stop with Ctrl+C and remove the key with Remove-Item Env:LLM_API_KEY.
Only unresolved mandatory fields are requested. Omitted claims mean unknown.
Exact quote and page, value boundaries, contextual role, identifier uniqueness,
date parsing and closed field schema are checked independently. These checks
cannot prove authenticity or guarantee semantic correctness. Unknown or mixed
types, conflicting labelled evidence, scans, unsupported layouts and ambiguous
identifiers remain pending. No OCR or document retrieval service.

Run the full suite with the project interpreter and -m pytest -q --cov=vendorguard.
The B1 test injects a controlled response, not evidence of live model accuracy.
For timing, run the script below from the root; the second submission deliberately
exercises duplicate screening, not a second clean approval.

```powershell
.\.vg\Scripts\python.exe -m tests.measure_m2
```
