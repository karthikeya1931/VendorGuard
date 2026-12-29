# GitHub publication readiness — 29 December 2026

**Publication update:** the verified UI branch was merged into master and pushed with authorization. Merge `03a2c8d0dd4ad0e31126c697ab469c58bcd30ddd`; [hosted CI](https://github.com/karthikeya1931/VendorGuard/actions/runs/52473574062) passed both jobs, **377 tests / 93% coverage**. Visibility remains private and the default branch remains main. The pre-publication checklist below is retained as historical evidence. Current Cloud preparation is [documented here](streamlit_community_cloud_readiness.md); no public app or database migration was created.

## Repository and release scope

- Existing origin: https://github.com/karthikeya1931/VendorGuard
- Branch: `master`. Remote HEAD before release: `3c2ade5d3e729df96cb05064af289b2063b175e8`.
- The repository already exists. **Do not create a second repository or replace origin.** Its visibility has not been changed in this task.
- Recommended name: **VendorGuard**.
- Description: **Evidence-grounded AI-assisted vendor onboarding prototype with document review, deterministic compliance rules and auditable correction workflows.**
- Topics: `python`, `streamlit`, `sqlite`, `vendor-onboarding`, `document-processing`, `groq`, `compliance`, `docker`, `github-actions`, `case-study`.
- Start private if disclosure approval is uncertain. Public is appropriate only after reviewing the synthetic fixtures, source/evaluation reports and scan findings. This remains a prototype, not document-authenticity verification or production compliance screening.

Source, tests, synthetic demo PDFs, hash-locked dependencies, architecture/docs, historical benchmark reports and CI configuration are intended for publication. Runtime DBs, raw resume credentials, environment files, local environments, sensitive logs and temporary validation images/files are not. Historical evaluation databases remain preserved locally but excluded from Git; published reports may reference those non-published databases. No historical score or ground truth is rewritten.

`.gitattributes` disables implicit line-ending conversion so SHA-256 fingerprinted evidence and frozen source bytes survive Windows/Linux clones unchanged. This does not change extraction logic.

## Local Docker verification

The existing Compose project is `zampaiassignment`, service `vendorguard`, host **8502** -> container **8501**. The image runs as UID **10001** and measures **880,054,182 bytes** (about 839 MiB). Build and Streamlit health passed. Startup logs showed normal Streamlit binding. A named volume `zampaiassignment_vendorguard-data` mounts at `/app/data`; database `/app/data/vendor.db`.

The application store initially contained zero applications/runs/master records/notifications. A separate technical SQLite probe on the same volume recorded a fingerprint of the untouched application database. After `docker compose restart`, then `docker compose up -d --force-recreate --no-build`, the marker and logical database fingerprint matched. Only the test's own probe file was removed; no user records or volumes were deleted. No vendor approvals were seeded. AI and email remained disabled throughout.

The audit checked final image configuration/history, `/app` files for local configured secret values, unexpected `.env`/secrets files, and the non-root UID. No matches were found. Runtime secrets injected through Compose are distinct from image contents and were not printed. This is a scoped/heuristic review, not a universal supply-chain attestation.

## CI behavior

[VendorGuard CI](../.github/workflows/ci.yml) is prepared for push and pull-request events. Ubuntu/Python 3.12 uses the existing hashed development lock. Ruff lint/format, all tests, XML/HTML coverage, JUnit reports, original fixture verification and candidate secret scanning run without real keys. Both jobs have 20-minute timeouts.

Docker validation builds the runtime image, checks imports and HTTP health, verifies an isolated SQLite marker after restart **and** container recreation, uploads sanitized diagnostics even on failure, and removes its own temporary container/volume in an always-run cleanup step. It never touches development volumes. Tests use mocked AI/email providers. No deployment workflow exists.

**Hosted GitHub Actions for the prepared release has not run.** A workflow badge/link is provided but is not evidence of a passing run. After an approved push, inspect actual run results and fix CI-specific failures without weakening tests.

## GitHub CLI and exact approval-gated steps

GitHub CLI was not found on PATH or the checked standard installation paths; authentication therefore could not be checked. Existing Git read access to origin works. No repository creation or push was attempted.

Install GitHub CLI using its [official Windows instructions](https://cli.github.com/), reopen the terminal, then:

```powershell
gh auth login --hostname github.com --git-protocol https --web
gh auth status
gh repo view karthikeya1931/VendorGuard
```

For this existing repository, only after explicit push approval:

```powershell
git status --short
git log -1 --oneline
git push origin master
gh run list --repo karthikeya1931/VendorGuard --workflow ci.yml --limit 5
# Copy the new run ID, then:
gh run watch RUN_ID --repo karthikeya1931/VendorGuard --exit-status
gh run view RUN_ID --repo karthikeya1931/VendorGuard --log-failed
```

If creating a genuinely new, separately approved repository instead (not needed for current origin):

```powershell
gh repo create VendorGuard --private --description "Evidence-grounded AI-assisted vendor onboarding prototype"
# Review the returned URL and choose the intended remote before any push.
```

Do not use `--public` or change existing repository visibility without explicit approval. Do not force-push. A rejected/non-fast-forward push requires inspecting remote changes, not overwriting them.

Workflow page: https://github.com/karthikeya1931/VendorGuard/actions/workflows/ci.yml . An actual run URL will only exist after a run is admitted. Final local verification results and commit reference are reported with this release; no Render or other public application hosting is part of this task.

## Actual final local checks

- Windows: **362 passed**, **92% coverage**, 74.67 seconds, five existing SWIG warnings.
- Linux Docker: **362 passed**, **92% coverage**, 52.27 seconds, five existing SWIG warnings. Tests ran with **network disabled**, read-only source mount and temporary test DBs; no live provider delivery/inference was possible.
- Ruff lint/format: passed (68 Python files). Original fixture verification: 13 PDFs, 15 pages, four GSTIN checksums, five contracts, hashes/evidence/watermarks passed.
- Workflow YAML triggers/always-run cleanup checked locally. Hosted workflow execution remains pending an approved push.
- Publication scan: 392 candidate files and 118 historical blobs at scan time, zero findings, image UID 10001, no detected private image files/configured values. Subsequent documentation/report additions are scanned before commit. Pattern and known-value scanning cannot prove absence of every possible secret.
- The temporary Linux test image was removed after verification. The user's Compose application/image/volume remain available, with health HTTP 200 at http://localhost:8502.

Full outputs: [Windows tests](github_publication_tests_windows.txt), [Linux tests](github_publication_tests_linux.txt), [sanitized secret audit](github_publication_security.json).

Remaining approval-gated work: review final commit, approve push, authenticate if necessary, push to existing origin, monitor actual hosted CI and address any CI-only failures. No application hosting is requested or performed.
