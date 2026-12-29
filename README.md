# VendorGuard

[![VendorGuard CI](https://github.com/karthikeya1931/VendorGuard/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/karthikeya1931/VendorGuard/actions/workflows/ci.yml)

**An evidence-grounded, AI-assisted vendor-onboarding and compliance-workflow prototype.**

Built for the **Zamp AI Solutions Associate PS-2 case study**. Python, Streamlit and SQLite provide a working document-first application with deterministic business decisions, explainable source evidence, correction/resubmission, procurement review and application history.

> Synthetic demonstration only. VendorGuard does not independently verify document authenticity, tax-registry status or bank ownership. It is **not production-ready**: diverse development and unseen holdout corpora produced **zero autonomous approvals**, despite successful original-fixture demonstrations.

## Business problem and solution

Procurement teams must collect tax and banking documents, reconcile identities, request corrections and prevent duplicate or risky registrations before a deadline. Manual review is repetitive and fragmented. VendorGuard turns that process into a traceable workflow: extract facts, ground each fact in its document, run explicit rules, persist one atomic decision and tell the vendor or reviewer what to do next. No estimated savings or throughput claims are presented as measured business impact.

## Application workflow

```mermaid
flowchart TD
    A[Contact details and three synthetic PDFs] --> B[Extract document facts]
    B --> C[Vendor reviews and confirms]
    C --> D[Current rules and transactional master screening]
    D --> E{Committed decision}
    E --> F[Approved]
    E --> G[Pending: vendor correction, human review or technical retry]
    E --> H[Rejected: confirmed fictional blocking policy]
    G --> I[Secure reference and resume token]
    I --> J[Replace only requested evidence]
    J --> B
    E --> K[Persisted notification and procurement history]
```

Only five contact inputs are requested: contact person, business email, mobile, product/service category and optional correspondence address. GST registration, corporate PAN and bank-verification PDFs supply business facts. Original evidence, vendor-declared information and corrections remain distinguishable. Auto-filled values are not treated as independent confirmation of their own source.

## Architecture

```mermaid
flowchart LR
    UI[Streamlit vendor and procurement views] --> P[Document-first review and authorized resume]
    P --> X[PDF safety and single-pass text/geometry]
    X --> D[Deterministic classification and candidates]
    D --> V[Independent role/conflict checks]
    V --> R[Unresolved-field router]
    R --> AI[Groq: classification or document/targeted extraction]
    AI --> EV[Strict Pydantic and source-evidence validation]
    EV --> C[Versioned extraction cache]
    R --> C
    C --> RULES[Deterministic decision-5.0 rules]
    RULES --> TX[SQLite atomic decision and master transaction]
    TX --> HISTORY[Applications, versions, runs, evidence and notifications]
    HISTORY --> UI
```

| Technology | Responsibility |
|---|---|
| Python 3.12 | Application and portable startup |
| Streamlit 1.51 | Vendor intake/review, tracking, procurement queue and dashboard |
| PyMuPDF | Text-readable PDF parsing and geometry; no OCR |
| Pydantic 2 | Canonical field and strict AI-response validation |
| RapidFuzz | Advisory near-name similarity; not critical identifier proof |
| SQLite | Transactions, idempotency, immutable history and extraction caches |
| Groq / `openai/gpt-oss-20b` | Bounded semantic interpretation of source text, never final business decisions |
| Pytest / Ruff | Offline regression, UI AppTests, lint and formatting |

### Extraction and AI boundaries

The frozen versions are **semantic-3.3**, **layout-5.3.schema-7** and **decision-5.0**. Label aliases, regex, layout and contextual candidates run first. Readable uncertain documents can use a separate semantic classification request. Known document types skip semantic classification. Extraction schemas contain only applicable canonical fields; isolated mandatory gaps can use targeted fallback. Multiple independently grounded classification quotations are supported. Encrypted, corrupt or image-only PDFs are not sent to AI without usable text.

The model receives source text and requested fields, not form answers, vendor-master records or ground truth. Strict JSON/Pydantic validation, original-page quotations, semantic roles and independent identifier/conflict scans determine what can be accepted. Repeated identical values are consistent; contradictory authoritative identifiers cannot be resolved by simply choosing a model answer. Prompt text treats documents as untrusted data. No tools, RAG, embeddings, vector database or external document retrieval are involved.

### Rules and safety

Final decisions are deterministic: confirmed blocking policy -> REJECTED; missing/conflicting mandatory evidence, correctable discrepancy or review condition -> PENDING; all required controls passed -> APPROVED. Controls include GST structure, applicable jurisdiction, checksum and embedded corporate PAN; PAN/GST consistency; private-limited scope; chronology; independent document names; account/IFSC consistency; duplicate registrations and shared banking across distinct identities. Current accounts and Regular GST registrations are automatically eligible only when all other checks pass. Unsupported recognized banking/registration categories require review, not coercion or fraud labelling. See [policy catalogue](docs/policy_5_0.md).

The prohibited-vendor registry is a **fictional internal demonstration**, not real-world sanctions screening. No real government or banking verification integration exists.

### Corrections, review and notifications

Application references and high-entropy resume tokens authorize vendor retrieval. Procurement access requires an environment-provided secret code; unset configuration fails closed. Corrected submissions retain application ID, increment version and create a new verification run. Only requested documents need replacement. Evidence and previous decisions remain accessible. Human review and technical retry are separate from vendor correction. Notifications are persisted in-app; optional SMTP is disabled by default. Mail-server acceptance is not proof of inbox delivery.

A shared procurement code is a prototype access mechanism, not enterprise authentication or per-user RBAC. HTTPS, strong secret configuration and synthetic-data-only scope remain deployment requirements.

### Persistence and caching

SQLite atomically commits decisions, notifications and approved-master updates; approval is not returned before commit. Stable submission IDs prevent accidental duplicate writes. State-dependent checks run transactionally. SHA-256 document hashes and extraction/prompt/config versions identify complete and partial extraction-cache entries. Source validation protects reuse. **Business decisions are never cached**: every current submission reruns business rules and master screening. A partial entry can require re-upload or reprocessing rather than stale reuse.

## Local installation

Python **3.12** is the tested runtime (local verification: 3.12.16).

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-dev.lock
Copy-Item .env.example .env
$env:LLM_ENABLED='false'
$env:EMAIL_ENABLED='false'
$env:DB_PATH='data/demo.db'
$env:PORT='8501'
.\.venv\Scripts\python.exe scripts/start.py
```

Linux/macOS:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-dev.lock
cp .env.example .env
LLM_ENABLED=false EMAIL_ENABLED=false DB_PATH=data/demo.db PORT=8501 .venv/bin/python scripts/start.py
```

Open **http://localhost:8501**. Existing workspace users may replace `.venv` with `.vg`. After selecting the Python 3.12 interpreter in VS Code, its **Run VendorGuard** task starts the isolated offline demo. Startup and health checks never call Groq. Enable paid inference only after separate authorization; existing local environment values take precedence over .env defaults.

The launcher binds `0.0.0.0`, validates PORT, creates the DB parent, performs idempotent schema initialization and then starts Streamlit. Windows keeps a waiting parent process; Linux replaces it so container signals reach Streamlit. Health: `/_stcore/health` (liveness, not external-provider readiness).

### Dependencies

`requirements.txt` / `requirements-dev.txt` list direct pins. `requirements.lock` and `requirements-dev.lock` pin transitive distributions with hashes for reproducible pip installation on supported platforms. `constraints-release.txt` records verified local versions. uv was used only to generate universal Python-3.12 lock files; it is not a runtime framework. The Docker base tag can receive upstream security patches and is not a bit-for-bit pinned OS image; pin an approved digest after an actual Docker build if required.

## Configuration

Copy [.env.example](.env.example); never commit actual secrets.

| Variable | Purpose / safe default |
|---|---|
| PORT | Streamlit port, default 8501; Render supplies its port |
| DB_PATH | SQLite path, default data/vendor.db; point inside a mounted persistent path in deployment |
| LLM_ENABLED | false by default; true permits user-triggered paid fallback |
| GROQ_API_KEY | Secret; mapped internally to LLM_API_KEY by the configuration loader |
| LLM_MODEL | openai/gpt-oss-20b; no automatic model switching |
| LLM_REASONING_EFFORT | low |
| LLM_MAX_OUTPUT_TOKENS / LLM_DOCUMENT_OUTPUT_TOKENS | Targeted 1800 / document 2400 |
| LLM_MAX_CALLS / LLM_MAX_RETRIES | Bounded workflow attempts / transient retries |
| LLM_REQUESTS_PER_MINUTE and token/time/cost settings | Pacing and local conservative budget controls; see example file |
| PROCUREMENT_ACCESS_CODE | Strong private access code; procurement is disabled when unset |
| DEMO_MODE | true exposes synthetic sample convenience; extraction/rules still execute |
| EMAIL_ENABLED | false; SMTP settings required for actual mail submission |
| MAX_PDF_BYTES / MAX_PDF_PAGES | Defaults 5 MiB / 5 pages |
| ACCOUNT_MIN / ACCOUNT_MAX | Configurable prototype account-length assumptions, not universal banking requirements |
| LLM_AUDIT_PAYLOADS | false; diagnostic payload capture should remain off outside controlled synthetic evaluation |

Avoid inserting credentials into command histories, image layers or YAML. The repository scanner is pattern-based, not a guarantee that every possible secret format is detectable.

## Docker

Install [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/) and start its Linux engine before running Compose. Docker is optional for native Python execution. Reopen VS Code after installation if Docker is not on PATH.

```bash
docker compose up --build -d
# Health: http://localhost:8501/_stcore/health
docker compose logs --tail=50 vendorguard
docker compose restart vendorguard
```

Compose uses `DEPLOY_LLM_ENABLED=false` by default so an old workstation `.env` enabling AI does not silently enable the container. Set it true only after authorization. `CONTAINER_DB_PATH` may override the database path; keep it under the volume mount for persistence.

The image runs as UID 10001, installs hashed runtime dependencies and contains only the app, runtime sources and original synthetic samples. A named volume stores `/app/data/vendor.db`. Configure `HOST_PORT`/`PORT` in the environment as needed. A bind-mounted host directory must be writable by UID 10001. Runtime secrets are passed as environment variables, never copied from .env into the image. `docker compose down` retains the named volume; deleting the volume deletes application data.

**Local Docker verification (29 December 2026):** image build, non-root startup, HTTP health, named-volume persistence after restart and forced container recreation passed. The verified Compose instance maps host port 8502 to container port 8501. The application database was initially empty; a separate marker database on the same volume proved persistence without seeding approvals. See [publication readiness](docs/github_publication_readiness.md).

## Render deployment

[render.yaml](render.yaml) describes a **paid disk-backed** Python service, with automatic deploys disabled. After repository approval/push, connect the repository via a Render Blueprint; review the paid plan/disk before creating resources. Set a strong PROCUREMENT_ACCESS_CODE and, only when inference is authorized, GROQ_API_KEY/LLM_ENABLED. Native Python version is pinned to 3.12.16; build installs requirements.lock; startup is `python scripts/start.py`; health path is `/_stcore/health`; SQLite resides at `/var/data/vendor.db` on the attached disk. Use one instance for this SQLite prototype.

Without a persistent disk, Render's filesystem is ephemeral: applications, tokens, uploads/evidence and caches can disappear on restart or redeploy. A free/ephemeral demo is disposable and must be clearly labelled; do not promise cross-deploy persistence. Only the disk mount path is persistent, not every file in the image. Render resources have **not** been created or deployed. See [exact release steps](docs/release_checklist.md), [Render disks](https://render.com/docs/disks), [Python version configuration](https://render.com/docs/python-version) and [Blueprint reference](https://render.com/docs/blueprint-spec).

## Demonstration scenarios

Original unchanged PDFs and contact instructions are in [demo-data](demo-data/README.md). [Five-minute script](docs/demo_script.md).

| Sequence | Expected original-fixture behavior |
|---|---|
| A1 | APPROVED, deterministic extraction, no Groq calls |
| B1 | APPROVED only when complete grounded narrative bank extraction succeeds; prior genuine live proof exists |
| C1 -> C2 | PENDING targeted PAN correction -> same application, version 2 APPROVED |
| D1 after A1 | PENDING / HIGH_RISK_MANUAL_REVIEW for shared account/IFSC |
| Fictional exclusion | REJECTED after an explicit operator adds the verified synthetic identity to the existing blocking registry |

There are three business edges: correction/resubmission, shared-bank review and fictional policy rejection. Do not hardcode outcomes or preload fake master approvals. The explicit demo-registry helper writes only a synthetic exclusion, not approvals.

Offline workflow verification: `python scripts/verify_demo.py` uses the controlled test provider, **not live AI**, and writes a fresh isolated data/offline-release-verification.db. For a repeated verification, pass a new `--db data/verification-2.db --report data/verification-2.json` rather than overwrite previous evidence. Its [report](docs/demo_verification.json) is labelled accordingly. Existing [historical real B1 evidence](docs/b1_live_evidence.json) is separately labelled. This release did not make a new paid request. Do not show mocked or historical inference as a fresh live call. Historical cache entries produced with a benchmark client may have incompatible cache keys for normal UI requests; do not rewrite keys to force a hit.

## Tests and CI

```bash
python -m ruff check .
python -m ruff format --check .
python -m pytest -q --cov=vendorguard --cov-report=term
python tests/fixtures/vendorguard_test_dataset/verify_fixtures.py
python scripts/check_repository.py
```

**VendorGuard CI** runs on pushes and pull requests on Ubuntu/Python 3.12, with 20-minute job timeouts. It installs hash-locked dependencies, runs Ruff lint/format, the full Pytest suite, coverage, original fixture integrity and the candidate secret scan. A separate Docker job builds, checks health and proves SQLite persistence across restart and recreation using an isolated CI-only volume. Always-run diagnostics and cleanup handle only CI resources. JUnit, XML/HTML coverage and sanitized container logs are workflow artifacts. AI/email tests use mocks; real credentials are not required. No CD is configured. The [first actual hosted release run](https://github.com/karthikeya1931/VendorGuard/actions/runs/52473574062) passed both jobs with **377 tests and 93% coverage**. The badge tracks **master**, not the unchanged default branch main; inspect the latest run for subsequent changes. See [publication history](docs/github_publication_readiness.md).

## Streamlit Community Cloud preparation

Deployment instructions and private secrets template: [guarded Cloud readiness](docs/streamlit_community_cloud_readiness.md). Select branch **master**, Python **3.12**, entry **community_cloud/streamlit_app.py**. This profile enforces zero live AI/SMTP requests and adds a private review-code gate and bounded activity/upload limits. It does not change the normal local application's extraction or business rules.

Cloud SQLite storage is **ephemeral**, so tracking history is not guaranteed after restarts or redeployment. [Database feasibility and recommendation](docs/database_feasibility_and_cloud_plan.md) compares SQLite, Turso/libSQL, Supabase and Neon. No database migration or public deployment has been performed. Public app visibility and GitHub repository visibility are separate; the repository remains private.

## Actual evaluation results

The original development corpus was reused during development; it is **not** an independent holdout. The later five-vendor corpus was new to the frozen implementation. Production did not read expected extracted values.

| Corpus / configuration | Present-field canonical accuracy | Classification | Actual approved vendors |
|---|---:|---:|---:|
| Original development baseline (older policy/evaluator) | 54/185 (29.2%) | 18/30 | 0/10 |
| Final development deterministic | 82/185 (44.3%) | 24/30 | 0/10 |
| Final development hybrid cold | 108/185 (58.4%) | 25/30 | 0/10 |
| Independent holdout deterministic | 40/93 (43.0%) | 12/15 | 0/5 |
| Independent holdout hybrid cold | 53/93 (57.0%) | 14/15 | 0/5 |

Raw exact match is separate: final-development hybrid cold 108/185 (58.4%); independent hybrid cold **47/93 (50.5%)**. Independent mandatory correctness was **49/80**; one of 15 documents was fully correct canonically. All five holdout applications stayed pending: four false non-approvals, zero observed false approvals, with the genuine conflicting-account case correctly routed to human review. Zero false approvals does not imply useful automation when nothing approves.

Final development used 37 actual inference attempts, estimated $0.00592382. Independent evaluation used nine, estimated $0.00159690. Warm development was limited to 12 additional attempts; independent warm made no paid calls and four applications retained unresolved budget-limited work. Do not combine 185- and 93-field denominators. Historical policy-only tests using oracle facts are business-rule controls, not PDF extraction or live AI success. Original fixture mocked tests and the prior genuine B1 live approval are separate evidence categories.

Reports: [final development](benchmark_results/final-development-decision-5-0/benchmark_report.md), [independent holdout](benchmark_results/independent-holdout-decision-5-0/benchmark_report.md), [controlled model comparison](benchmark_results/controlled-model-comparison/report.md), [policy-only comparison](benchmark_results/policy-5-0-only/comparison.csv).

## Known limitations and future work

- Unfamiliar layouts, exact quotations, field roles, optional ambiguities and candidate normalization still cause failures; autonomous approval did not generalize successfully.
- Scanned/image-only or encrypted PDFs are unsupported; no OCR implementation.
- Source grounding establishes text consistency, not authenticity or external legal/banking verification.
- A single successful B1 run does not establish repeatability or universal model reliability. Rate limits and costs remain provider-dependent.
- SQLite and shared-code procurement access suit a single-instance synthetic prototype, not a hardened multi-tenant deployment.
- Persistent storage, backup/recovery and actual hosted browser flows require explicit deployment verification. SMTP delivery is not guaranteed by in-app notification creation.

Future work requires a separately approved scope: stronger procurement authentication, repeatable independent evaluation, reviewed schema/layout coverage, real verification integrations and evidence-aware operational hardening. Extraction optimization is currently frozen; no further model comparison or architecture redesign is part of this submission.

## Vendor UX and email notifications

Vendor screens present business actions without internal rule/evidence clutter; authorized procurement retains the full audit and bounded email retry. See [SMTP configuration](docs/email.md) and [targeted release details](docs/vendor_ux_email_release.md). No live mail test is claimed.
