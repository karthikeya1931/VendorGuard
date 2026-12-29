# Release readiness and approval checklist

Status: **locally prepared deployment candidate**, synthetic prototype only. No GitHub push, external deployment or new paid inference has been performed. Frozen extraction/policy files remain unchanged; presentation/packaging, evaluation verification and documentation are the only release work.

## Completed locally

- [x] Original PDFs copied byte-for-byte into labelled demo-data with contact values, processing order, expected decisions and guide.
- [x] Offline normal-workflow A1/B1/C1/C2/D1 plus fictional rejection verified, with B1 explicitly MOCKED for this verification.
- [x] Prior genuine B1 live approval/evidence preserved separately with provenance; no fresh live claim.
- [x] Actual browser A1 extraction/review/confirmation -> APPROVED, zero inference calls.
- [x] Procurement access gate visible; vendor/procurement navigation and minimal form reviewed. Existing AppTests cover authenticated dashboards, tracking, correction, errors and history.
- [x] Isolated verification DB: six runs, five unique applications, six versions, six notifications, three approved masters. Dashboard: three approved / one pending / one rejected, 60% approval rate, one high-risk case. These verification figures include mocked B1 and are not benchmark metrics.
- [x] Browser smoke DB A1: one run/master/notification/access record. Health HTTP 200 before/after native server restart, records preserved.
- [x] Portable PORT-aware launcher: 0.0.0.0, idempotent database setup, Windows process waiting and Linux exec handoff.
- [x] Runtime/dev universal Python-3.12 transitive hash locks generated against tested local version constraints.
- [x] Dockerfile, dockerignore, Compose named volume, non-root runtime and healthcheck prepared.
- [x] CI push/PR configuration: hashed installation, Ruff lint/format, full Pytest/coverage, original fixture integrity and Docker health/restart-persistence job. No real API key required; no automatic live inference.
- [x] Render paid persistent-disk Blueprint and ephemeral limitations documented. Automatic deploy disabled.
- [x] README, diagrams, measured benchmarks/limits, five-minute script and submission caveats completed.
- [x] Current tracked/candidate secret-signature scan found no provider/private-key signatures; .env/venvs/databases/logs are ignored. Pattern scanning is not complete credential assurance.

Actual test output: release_tests.txt and release_locked_tests.txt. Measured final results: **346 passed / 93% coverage** in both the existing environment (62.80 s) and a fresh hash-locked environment (66.50 s), with five preexisting SWIG warnings. Ruff lint and format checks pass. Fresh universal hash-lock installation was verified on Windows; Linux/Docker verification remains pending. Original fixture verification passed: 13 PDFs / 15 pages, four GSTIN checksums and five contracts. YAML syntax validation passed for Compose, Render and CI configurations; all 51 fresh-environment packages are compatible. Final integrity checks verified 202 frozen file fingerprints with zero mismatches. See release_browser_verification.json and demo_verification.json for persisted verification data.

## Remaining blockers / manual checks

- [ ] **Docker unavailable locally:** build/container startup/volume restart test has not been executed on this machine. Run the commands below on a Docker-capable host or review the CI job after an approved push. Do not call the prepared job a passed CI run.
- [ ] Fresh B1 live inference requires separate approval. Prior genuine evidence and mocked regressions are available; no guarantee of repeated successful extraction.
- [ ] Final human recording walkthrough of C1/C2 token handling, D1 queue and fictional registry in the intended demonstration DB; keep all tokens/access codes off-screen.
- [ ] Review final staged diff, candidate-file scan, secrets and historical Git exposure before making the repository public. Do not publish .env, passwords, private SMTP configuration, runtime DBs or sensitive logs.
- [ ] Approve paid Render plan/disk and repository publication. No external resources exist from this release task.
- [ ] Hosted smoke tests, redeploy persistence and HTTPS/upload behavior require the actual approved deployment.
- [ ] Confirm the strict synthetic scope: private procurement code is not SSO/RBAC, no real authenticity/tax/bank verification, no independent-holdout automatic approvals.

## Exact local verification commands (PowerShell)

```powershell
.\.vg\Scripts\python.exe -m ruff check .
.\.vg\Scripts\python.exe -m ruff format --check .
.\.vg\Scripts\python.exe -m pytest -q --cov=vendorguard --cov-report=term
.\.vg\Scripts\python.exe tests/fixtures/vendorguard_test_dataset/verify_fixtures.py
.\.vg\Scripts\python.exe scripts/check_repository.py
$env:LLM_ENABLED='false'
$env:EMAIL_ENABLED='false'
$env:DB_PATH='data/demo.db'
$env:PORT='8501'
.\.vg\Scripts\python.exe scripts/start.py
```

Use a new DB path if a previous demonstration exists; do not delete useful history. Set a strong procurement code privately before launching. Startup itself makes no paid request. Open http://localhost:8501; liveness http://localhost:8501/_stcore/health.

## Docker validation, when available

```bash
docker compose config --quiet
docker compose build
docker compose up -d
curl --fail http://localhost:8501/_stcore/health
# Complete A1 through the browser and record its reference/token privately.
docker compose restart vendorguard
curl --fail http://localhost:8501/_stcore/health
# Retrieve the same application and inspect dashboard/history after restart.
```

The Compose named volume must remain mounted. A bind mount needs UID 10001 write access. Do not remove the volume as a restart test. Docker uses Linux dependencies, so the CI image build still matters even after successful Windows lock installation. The image base tag is not an immutable digest; pin a reviewed digest after an actual build if full image reproducibility is required.

## GitHub push ? only AFTER approval of repository state

The current branch is master and an origin remote is configured. Verify that origin is the intended repository privately before publishing.

```powershell
git status --short
.\.vg\Scripts\python.exe scripts/check_repository.py
git check-ignore .env data/demo.db .vg/Scripts/python.exe
git add .
git diff --cached --stat
git diff --cached --name-only
# Review staged contents locally; do not paste credentials into chat or logs.
git commit -m "Prepare VendorGuard deployment and case-study submission"
git push -u origin master
```

Do not blindly stage ignored files with -f. Reports and synthetic fixture/evaluation artifacts remain available; runtime DBs and local dependency environments are deliberately excluded. If the origin needs changing, configure its correct URL only after approval. CI should run automatically after an approved push; inspect both Python and Docker job results before deployment.

## Render deployment ? only AFTER approval

1. Push the reviewed branch and wait for CI. In Render, choose New -> Blueprint and connect the intended GitHub repository/branch. Detect render.yaml.
2. Review the starter paid service and 1 GB disk charges before confirming. The disk must mount at /var/data and DB_PATH must be /var/data/vendor.db. Keep one application instance.
3. Set PROCUREMENT_ACCESS_CODE to a new strong private value. Set GROQ_API_KEY only through Render environment secrets. Keep LLM_ENABLED=false unless a new inference budget is authorized. EMAIL_ENABLED=false unless an actual SMTP test is separately requested. Do not reuse example/test access codes.
4. Confirm PYTHON_VERSION=3.12.16; build command `pip install --require-hashes -r requirements.lock`; start `python scripts/start.py`; health path `/_stcore/health`. PORT is supplied by Render; the launcher binds 0.0.0.0. autoDeployTrigger is off.
5. Deploy only after the resource approval. Inspect sanitized startup logs for successful Streamlit binding and SQLite initialization; do not print keys.
6. Set VENDORGUARD_URL to the actual HTTPS service URL if application links/email are later enabled. No emails are claimed from local notification creation.
7. If selecting a free/ephemeral alternative, remove the disk declaration and use a writable path, but label the site disposable: applications, evidence, tokens and caches can disappear after restart/redeploy. No persistence guarantee without an actual persistent disk.

Primary references: https://render.com/docs/disks, https://render.com/docs/python-version and https://render.com/docs/blueprint-spec. Only writes under the disk mount are persistent. A new Blueprint's sync:false secret prompts are not a substitute for checking environment values on subsequent deployments.

## Post-deployment smoke test

- GET /_stcore/health -> HTTP 200 and open the HTTPS vendor page.
- Verify contact validation, PDF limits, review/confirm, reference/token and no-credentials procurement gate.
- With AI disabled, submit original A1 in a clean deployed synthetic store; check committed APPROVED and one master record. Test duplicate click does not duplicate the record.
- C1 -> targeted correction; securely resume and replace PAN only -> same ID/version 2. Test an invalid token cannot retrieve it.
- D1 after A1 -> shared-bank review, no other vendor identity disclosed.
- Explicit fictional exclusion on a separate new submission -> REJECTED, no rejected-case master write.
- Confirm dashboard/application counts, history, notification accessibility, method/cache/latency panels; no claim that email was delivered.
- Restart/redeploy the disk-backed service and retrieve the same application using the saved token. Check records and extraction evidence persist. For ephemeral hosting, explicitly expect loss and do not mark this check passed.
- Inspect current API ledger only after any separately authorized live AI test; do not use a model call as a health probe.
- Preserve a SQLite-consistent backup using SQLite's backup API and export it off the service before any destructive maintenance; a snapshot of a running custom database alone is not a complete recovery strategy.

## Submission positioning

Describe VendorGuard as an evidence-grounded AI-assisted workflow prototype. Original fixtures demonstrate a happy path and three business edges; mocked tests, historical real AI, policy-only controls, development evaluation and genuinely unseen holdout results are different evidence categories. The unseen cold run recovered 53/93 canonical present fields but approved zero of four expected-approval vendors. That limitation must remain visible in the submission.

## Subsequent targeted UX/email verification

The later [vendor UX/email release](vendor_ux_email_release.md) supersedes the test count above: 362 passed, 92% coverage. SMTP transport is implemented and mocked-tested; real recipient acceptance remains approval-gated. See [email setup](email.md). Historical release evidence above is retained rather than overwritten.
