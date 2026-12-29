# Milestones 5?6 file inventory

## Runtime packaging and presentation

- app.py: shield page icon and concise, consistent vendor/procurement navigation captions. No extraction or decision changes.
- scripts/start.py: portable environment/PORT-aware launcher with idempotent SQLite initialization.
- scripts/healthcheck.py: local HTTP liveness probe, no provider calls.
- Dockerfile, .dockerignore, docker-compose.yml: non-root runtime, hashed dependencies, named data volume, explicit AI opt-in and healthcheck.
- render.yaml and .python-version: Python 3.12.16, paid disk path, environment secrets, manual deployment trigger and health endpoint.
- .github/workflows/ci.yml: offline tests/lint/format/coverage/fixture checks plus Docker build/import/health/restart-persistence validation.
- requirements.lock, requirements-dev.lock, constraints-release.txt: pinned/hash-verified dependency resolution from the tested environment.
- .env.example, .gitignore and .vscode/tasks.json: deployment placeholders, ignored private/runtime files and offline-by-default launch tasks.

## Demonstration and submission

- demo-data/: thirteen unchanged original PDFs (deduplicated scenario paths), scenarios.json with valid fictional mobile contacts, and a human-readable source/contact guide.
- scripts/verify_demo.py: explicitly mocked-AI offline original-case acceptance verification; refuses to overwrite an existing DB and supports separate --db/--report paths.
- scripts/demo_registry.py: explicit fictional blocking-registry setup only; never seeds approved records.
- scripts/check_repository.py: candidate secret-signature scanner reporting filenames/line numbers, not secret values.
- README.md: professional project/architecture/workflow/install/deployment/demo/benchmark/limitations overview with Mermaid diagrams.
- docs/demo_script.md: five-minute happy path + correction/shared-bank/prohibited edges; honest AI fallback recording sequence.
- docs/release_checklist.md: actual local verification, pending Docker/hosted/manual checks, exact push and Render steps.
- docs/demo_verification.json, docs/b1_live_evidence.json, docs/release_browser_verification.json: labelled offline mocked, historical genuine-live, and actual browser/restart evidence respectively.
- docs/release_tests.txt, docs/release_locked_tests.txt, docs/repository_security_review.json: actual test/coverage and signature-review results.

All vendorguard extraction, alias, evidence, business-policy, authorization and transaction implementation files remain byte-identical to the accepted freeze. Original fixtures, development/holdout source data and historical benchmark artifacts remain unchanged. Local verification DBs, the temporary clean dependency environment and install logs remain under ignored data/; no credentials were written into release files. No push, deployment resource creation or new paid inference was performed.
