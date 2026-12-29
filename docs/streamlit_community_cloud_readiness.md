# Streamlit Community Cloud — guarded deployment preparation

No app has been deployed and no service/account resource has been created. Publication to the existing private GitHub repository is authorized separately from public deployment. The database recommendation is [documented separately](database_feasibility_and_cloud_plan.md); no migration was implemented.

## Verified publication

The UI branch was merged with a history-preserving merge into `master` and pushed to [VendorGuard](https://github.com/karthikeya1931/VendorGuard). Merge commit: `03a2c8d0dd4ad0e31126c697ab469c58bcd30ddd`.

[Actual hosted Actions run](https://github.com/karthikeya1931/VendorGuard/actions/runs/52473574062): **success**, Python test job **377 passed / 93% coverage**, Docker job **success**, including health, restart/recreation persistence, diagnostics and cleanup. Original release `628cf4c...` and UI commit `800479a...` remain in history. Repository visibility remains **private**; default branch remains **main**. The release is on **master**—select it explicitly.

The cloud-readiness additions have their own subsequent verification; they do not create a public app or migrate data.

## Entry point and dependencies

- Choose **Python 3.12** in Advanced settings. The existing application was verified on Windows and Linux with Python 3.12; do not accept a newer default interpreter without testing.
- Entry point: **`community_cloud/streamlit_app.py`**. It gates the unchanged `app.py`; do not select `scripts/start.py` (Cloud runs Streamlit itself).
- `community_cloud/requirements.txt` uses `--require-hashes` and the existing `requirements.lock`. The entry directory's dependency file takes precedence over the root's direct-pin file. No new runtime package or remote DB driver is needed.
- Root `.streamlit/config.toml` supplies the accepted dark theme, private error display and 5 MiB frontend upload ceiling. Backend PDF checks still validate signatures/readability, with at most 5 MiB and 5 pages per document in this profile.
- Cloud executes from the repository root; the wrapper adds that root to Python's import path before importing the original app.

Primary references: [deployment/Python settings](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), [dependency priority](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies), [file organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization).

## Cost and abuse controls in the prepared public profile

The current engine's request/token/cost budgets reset per operation; provider pacing is not a durable global spending cap. The public wrapper therefore **enforces** LLM_ENABLED=false, LLM_MAX_CALLS=0 and EMAIL_ENABLED=false even if a mistaken secret attempts to enable them.

| Control | Enforced behavior |
|---|---|
| Global/per-session inference | **0 live requests**, not merely a suggested setting |
| Email | **0 SMTP attempts** from this entry point; in-app notifications and outbox states remain available |
| Entry access | Private review code, at least 24 characters; missing/weak configuration fails closed |
| Procurement | Separate existing procurement authorization; a configured code must be different and at least 24 characters |
| Login attempts | At most 5/session/minute and 30/process/minute |
| Script activity | At most 60 reruns/session/10 minutes and 180/process/10 minutes; includes normal widget interactions, not just submissions |
| Uploads | Three existing PDF slots, frontend max 5 MiB each, backend capped at 5 MiB / 5 pages; stricter configured limits are preserved |
| Secrets | Root private Cloud secrets; never committed, printed or included in tracking URLs |

Process/session quotas reset on restart and are not a distributed durable limiter or full DDoS protection. Their reset cannot create paid AI/email expenditure because those services are hard-off. A refresh can create a new session, but it cannot exceed the process-wide rate while that process runs. Keep the review code private and provide it separately to assignment reviewers. This is a publicly reachable review-code-gated prototype, not anonymous unrestricted onboarding or SSO/RBAC.

For a later live-AI public profile, obtain approval and add a durable global/day and per-session reservation ledger at the provider boundary, including classification, extraction and retries. Backend limits must cover vendor and procurement paths and survive restarts. Do not rely on one UI counter or client-provided IDs. This work has **not** been implemented or authorized by merely setting a key.

## Private secrets template

Copy [the placeholder template](../community_cloud/secrets.example.toml) into Cloud Advanced settings -> Secrets. All values consumed through os.environ must be strings. Generate two different private codes locally with `python -c "import secrets; print(secrets.token_urlsafe(32))"`; do not paste their generated values into chat or Git.

```toml
PUBLIC_DEMO_ACCESS_CODE = "REPLACE_WITH_A_PRIVATE_RANDOM_REVIEW_CODE"
PROCUREMENT_ACCESS_CODE = "REPLACE_WITH_A_DIFFERENT_PRIVATE_ADMIN_CODE"
DB_PATH = "data/community-demo.db"
DEMO_MODE = "true"
LLM_ENABLED = "false"
LLM_MAX_CALLS = "0"
LLM_MODEL = "openai/gpt-oss-20b"
EMAIL_ENABLED = "false"
MAX_PDF_BYTES = "5242880"
MAX_PDF_PAGES = "5"
PUBLIC_APP_URL = ""
PROCUREMENT_CONTACT_EMAIL = ""
```

Replace the codes with genuinely random values, not these readable placeholders. PROCUREMENT_CONTACT_EMAIL may be a deliberately public business-contact address. After deployment approval, PUBLIC_APP_URL can be the assigned HTTPS URL. No Groq/SMTP credentials are needed in this zero-cost profile. [Root-level secret environment behavior](https://docs.streamlit.io/develop/concepts/connections/secrets-management)

DB_PATH is a local ephemeral file, not a remote database connection. **DATABASE_URL, TURSO_DATABASE_URL and TURSO_AUTH_TOKEN are not implemented configuration switches.** Adding them will not migrate the database.

## Groq and email assessment

The existing GPT-OSS 20B integration, versioned caching, source validation, pacing and bounded retries are unchanged. The wrapper does not call the model. B1 may remain pending with AI disabled; historical genuine B1 evidence and normal mocked tests must not be presented as a new public live success.

The SMTP transport supports authenticated STARTTLS/587 or SSL/465. Mocked transport/idempotency tests passed, but **Community Cloud outbound SMTP connectivity has not been tested or confirmed for this account**. Do not transfer Render's restrictions to Streamlit by assumption, or claim that Gmail delivery will work there. The public profile does not load email credentials or send test mail. Enabling email later needs an approved recipient, connectivity check, recipient allowlist/consent and global abuse controls; existing per-event idempotency alone does not prevent many new applications sending to arbitrary recipients. If SMTP is unavailable, any HTTPS email adapter would be a separately approved integration, not a silent substitution.

## Deployment steps — STOP before deployment until approved

1. Review the current successful CI run and the database decision. Confirm acceptance of disposable SQLite storage or approve a separate persistence project first.
2. Sign in at https://share.streamlit.io using the GitHub account with access to `karthikeya1931/VendorGuard`; authorize Community Cloud's access to this private repository. Do not change GitHub visibility.
3. Choose Create app -> Existing repository: `karthikeya1931/VendorGuard`; branch **master**; main file **community_cloud/streamlit_app.py**. Enter the coordinates manually if not suggested.
4. Advanced settings: **Python 3.12**; paste the private secrets template with strong distinct codes. Keep live services disabled.
5. **Wait for explicit public deployment approval before clicking Deploy.** No app URL is claimed before that step.
6. After approval, deploy and inspect installation/startup logs privately. Confirm installation uses the entry-directory requirements file and pinned/hash-locked dependencies. `/_stcore/health` is a liveness check only: it can return 200 while a missing review-code configuration intentionally stops the application, so also verify the access gate and actual vendor UI.
7. Apps from private repos start private. If public reachability is approved, change **app Sharing** to public; this does not require changing repository visibility. The private review-code gate remains. [Official app sharing instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app)
8. Test without secrets exposed: missing/wrong review code denied; correct code opens vendor UI; missing/wrong procurement code reveals no dashboard. Upload original A1 -> Approved; C1 -> PAN correction; C2 same application/version 2; D1 after A1 -> Under review with no reupload. Test fictional rejection separately using the existing explicit operator-controlled synthetic registry, never a fake approved record. Cloud has no assumed public shell; do not invent a registry administration screen that does not exist.
9. Verify actual stored latest statuses, notifications and dashboard counts. Check outbox says disabled/not configured and API calls are zero. Record references/tokens privately. Do not send emails or make inference as health checks.
10. Record the public URL, Python/dependency versions, actual smoke results and known data-reset limitation in the submission. Keep a local Docker demonstration/recording as fallback. Do not promise post-restart tracking continuity on this storage.

Official Cloud documentation notes that local files can be deleted and inactive apps can sleep; account/OAuth access and service availability remain external dependencies. No wake-up guarantee is made for the recording deadline. [Persistence](https://docs.streamlit.io/develop/concepts/connections/connecting-to-data), [app management](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app)

## Remaining decisions and indicative time

Local readiness verification: **390 tests passed / 93% coverage** (including 13 new guard/configuration tests), Ruff passed, original fixture integrity passed. Linux Docker validated the Cloud requirements include against the existing hash lock with networking disabled; no new dependency was installed. No live inference, SMTP delivery, remote database access or database migration was used for these checks. Hosted CI for the merged UI release passed as recorded above; subsequent preparation commits must also pass the actual hosted workflow before deployment.

- Approve ephemeral SQLite for the assignment public preview, or approve a scoped remote-storage spike. No migration has begun.
- Approve public deployment and privately configure the two codes/account access.
- Allow roughly **30–60 minutes after approval** for account access, initial build and smoke checks; this is an estimate, not a measured deployment guarantee.
- Durable Turso migration is estimated at 2–4 engineer-days; Postgres at 4–7. Live public AI/email need separate security/budget and recipient authorization. These are not prerequisites for a guarded zero-cost workflow demonstration, but their absence must be disclosed.
- A brand-new cloud SQLite database has no fictional exclusion registry entry. The current app has no registry-administration UI and Cloud has no assumed shell. A live cloud registry-rejection demonstration therefore needs a separately approved secure bootstrap/administration mechanism, or use the already verified local recording/screenshots for that case. Do not silently seed an approved vendor or claim that an empty registry produced rejection.
