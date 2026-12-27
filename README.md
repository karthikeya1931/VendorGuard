# VendorGuard

Local synthetic vendor onboarding: document extraction, evidence-backed rules,
versioned SQLite audit, vendor tracking and a gated procurement dashboard.
**M4 implemented.** No real KYC, bank ownership, sanctions or document-authenticity
claim. No OCR, production authentication or public hosting. Optional SMTP
application emails require local configuration; see [email setup](docs/email.md).

## Run in this Windows workspace

~~~powershell
Set-Location 'C:\study material\ZAMP AI assignment'
.\.vg\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8504 --server.maxUploadSize 5
~~~

Or use VS Code **Tasks: Run Task → Run VendorGuard M4 Demo**. Open
http://127.0.0.1:8504. Keep the terminal running. The VS Code task uses a separate
data/m4-demo.db and enables Groq; the command above uses configured shell/.env
settings. DB_PATH selects the database. Never delete an active DB or its WAL.

## Fresh environment

Python 3.12 is the tested runtime.

~~~powershell
py -3.12 -m venv .vg
.\.vg\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.vg\Scripts\python.exe scripts/build_demo_inputs.py
~~~

Linux: use python3.12 -m venv .vg, then . .vg/bin/activate and python/ruff.
Set variables with export instead of PowerShell's $env:NAME.

Copy .env.example to .env only if you do not already have local settings.
Set a private PROCUREMENT_ACCESS_CODE for the internal dashboard.
The existing workspace has one configured in ignored .env. Do not share it.
GROQ_API_KEY or LLM_API_KEY is accepted. LLM_ENABLED defaults false.
Restart after changing settings. No key is needed for deterministic examples.

## Vendor journey

1. Select **New application**. Enter contact person, business email, Indian mobile,
   category and optional correspondence address.
2. Upload GST, company PAN and bank PDFs, or select an input-only synthetic sample.
   The sample contact button does not invent a mobile number; supply a fictional one.
3. Select **Extract documents**. Review auto-populated facts, source labels and
   original evidence. Manual corrections are retained separately.
4. Confirm the review, then select **Confirm and verify**.
5. Save the copyable reference and private resume token. Repeated unchanged
   submission returns the same record.
6. Use **Track or correct existing application** with reference and token for
   status, inbox and immutable version history. Pending cases may replace only
   problematic PDFs, retaining other sources.

Company scope is private limited only. Contact format mistakes are corrected
before final submission, not classified as policy rejection.

## Procurement

Choose the separate **Procurement dashboard** workspace and supply the configured
internal access code. Counts use each application's latest version; run counts
are separate. Latency, issue categories, extraction/cache/API attempts and known
tokens come from SQLite. Missing usage remains unknown. The restricted review queue
supports specific correction requests, scoped review-flag resolution, retain-pending
and configured policy rejection. Mandatory tax/identity/document controls cannot be
waived. See the [decision/action matrix and manual demo](docs/resolution_workflow.md).

## Verification

~~~powershell
.\.vg\Scripts\ruff.exe check .
.\.vg\Scripts\python.exe -m pytest -q --cov=vendorguard
.\.vg\Scripts\python.exe tests/fixtures/vendorguard_test_dataset/verify_fixtures.py
~~~

Normal tests use injected responses, not live API calls. The separate
python -m evaluation.m3 --live command explicitly sends synthetic B1 bank text
to Groq and refuses an existing database. Ground truth is used only in test/dev
evaluation and the input-only sample-generation script, never runtime decisions.

See [M4 design and demonstration](docs/m4.md), [M3 lifecycle](docs/m3.md),
[extraction design](docs/extraction.md), and [business rules](docs/rules.md).
