# VendorGuard UI redesign review

**Branch:** `feature/ui-redesign`, based on immutable release `628cf4c7c3641386a6f2e0e430404d16370512ab`. Local preview only: no push, merge, public hosting or deployment.

## Design and scope

The [reference site](https://zamp-analyst-careers.zampapps.com/) was inspected for broad design principles: dark layered surfaces, strong typography, restrained blue accents, generous spacing and clear workflow states. No logo, copy, source, imagery or other branding was copied. VendorGuard uses its own VG mark, original copy, local CSS and native Streamlit controls. No frontend framework, JavaScript extension, CDN asset or production dependency was added.

The vendor view now uses a welcome header, a compact journey selector, contact form and bordered document cards. Submitted documents collapse during review; provenance is secondary, not a repeated primary table. Decisions retain the existing safe messages and now have a prominent next action. Tracking credentials are available only in a collapsed save/copy section; credential inputs disappear after successful retrieval. The full existing reference is retained for compatibility, rather than adding a new identifier or weakening token authorization.

Procurement is overview-first: current application counts, approval/correction/review metrics, then Applications / Review queue / Operations / Notifications tabs. Actual records drive activity, filters and queues. Rules, evidence, versions, reviewer actions, email retry/audit and diagnostics remain behind the existing procurement authorization check. Tabs are never built before authorization.

## Files changed

| File | Responsibility |
|---|---|
| `app.py` | Workspace shell, sidebar and original welcome copy |
| `.streamlit/config.toml` | Native dark theme; vendor-safe uncaught exception display |
| `vendorguard/styles.css` | Scoped cards, typography, active states, responsive layouts and reduced-motion support |
| `vendorguard/design.py` | Static trusted layout fragments; no PDF/vendor HTML interpolation |
| `vendorguard/ui.py` | Native forms/cards, authorized dashboard hierarchy, tracking handoff and stage rendering |
| `vendorguard/ui_workflow.py` | Read-only workflow states from actual events and stored records |
| `vendorguard/email_templates.py` | Escaped, self-contained HTML presentation; no remote assets |
| `vendorguard/email_delivery.py` | HTML renderer integration and subject punctuation only; transport, recipients, triggers and outbox handling preserved |
| `Dockerfile` | Copy the public theme configuration only, not Streamlit secrets |
| `tests/test_ui_redesign.py` | Stage honesty, HTML escaping, auth gates, cache/AI presentation, delivery semantics and tracking regressions |
| This directory | Screenshots and measured verification reports |

No extraction code, prompts, aliases, evidence validation, business policy, SQLite schema/migration, authorization implementation, workflow engine, caching or benchmark artifact was changed. Existing regression tests are unchanged; new tests add presentation coverage.

## Real processing, not an animation

The three-step welcome guide is explicitly a guide, not execution status. Processing cards are separate and use only existing callback events, document metadata, saved rules, committed decisions and persisted notification/delivery states.

- Pending = no supported completion yet; active = the execution callback indicates current work.
- Completed = that step executed, **not** that its business checks passed.
- Failed = receipt/extraction/check completion or delivery could not be established.
- Skipped AI = no new inference call recorded, including cache reuse.
- Final decision does not complete before the commit callback; progress cannot reach 100% before the workflow returns its committed outcome.
- Notification creation and SMTP delivery are distinct. Disabled/sample email is labelled as such. SMTP acceptance explicitly leaves inbox delivery unconfirmed; uncertain delivery remains pending.

There is no provider request-start callback in the frozen architecture. The UI therefore reports AI attempts after the existing attempt metadata arrives; it does not pretend to observe token streaming or fabricate an active AI stage. Legacy missing metadata stays incomplete/pending rather than inventing completion.

## Visual comparison

Screenshots were taken from the original release container and an isolated redesigned application. Phone captures use a real 390px browser viewport with the native sidebar closed; desktop uses 1440px. Streamlit has an internal scroll surface, so separate captures show lower sections rather than claiming one image contains the entire app. Tokens/access codes are hidden. The reference website screenshot was used locally for inspection only and is not included.

| View | Before | After |
|---|---|---|
| Vendor welcome, desktop | [Before](before-vendor-desktop.png) | [After](after-vendor-desktop.png) |
| Vendor welcome, 390px | [Before](before-vendor-narrow.png) | [After](after-vendor-narrow.png) |
| Procurement access | [Before](before-procurement-gate.png) | [After](after-procurement-gate.png) |

Additional views: [upload cards](after-upload-cards-desktop.png), [phone uploads](after-upload-cards-narrow.png), [approval](after-approved-desktop.png), [action required](after-correction-desktop.png), [PAN-only replacement](after-targeted-pan-replacement.png), [human review](after-human-review-desktop.png), [rejection](after-rejected-desktop.png), [procurement overview](after-procurement-desktop.png), [phone procurement](after-procurement-narrow.png), [application table](after-application-table.png), [review queue](after-review-queue.png), [operations](after-operations.png), [processing summary](after-workflow-desktop.png), [HTML email preview — not sent](email-preview-not-sent.png).

The baseline procurement screenshot is an unauthorized empty-store gate; the redesigned authorized dashboard shows the genuine isolated browser-test records. These are layout illustrations, not a like-for-like business-performance comparison.

## Workflow verification

[Browser results](browser_verification.json) record the actual upload/review/confirm workflow:

- A1 -> APPROVED; two independent original PDF identity sources and all existing checks preserved.
- C1 -> PENDING / Action required; correction exposed exactly one PAN upload slot.
- C2 -> APPROVED, same application ID and version 2; unaffected PDFs retained.
- D1 after A1 -> PENDING / Under review; no vendor upload or correction button offered.
- Explicit fictional exclusion -> REJECTED / Not approved; no rejected-case master write.

Persisted result: **4 unique applications, 5 runs/versions, 2 approved master records, 5 in-app notifications and 5 outbox events**. No paid inference or real email delivery occurred. Tracking token recovery was exercised only in this disposable QA database; private tokens were not saved in reports or screenshots.

The separate original five-case offline acceptance verification also passed, including B1 with an explicitly controlled mocked provider. It is not a new live AI demonstration. Existing historical genuine B1 evidence and all benchmark disclosures remain unchanged.

## Manual review

The redesigned Docker preview runs at **http://localhost:18507** with an isolated named volume, AI/email disabled, and procurement disabled unless a private access code is explicitly configured. Original release Docker remains at **http://localhost:8502**, unchanged. The native QA store is separate and contains the test registry entry; do not treat it as a fresh happy-path store.

For a native preview, check out this branch and run `scripts/start.py` with LLM_ENABLED=false, EMAIL_ENABLED=false, PORT set to an unused port and DB_PATH pointing to a new isolated file. Configure PROCUREMENT_ACCESS_CODE privately to inspect the internal dashboard. Use [original demo instructions](../../demo-data/README.md). Never publish the private code/token or claim mocked/historical AI is live.

## Remaining limitations

- The existing full application reference remains inside the private credentials section; no short-reference database migration was introduced.
- CSS targets the pinned Streamlit version's native component structure. Recheck accessibility/responsiveness after upgrading Streamlit.
- The native sidebar overlays content while open on a phone, as intended; use its collapse control to return to the form. Fresh phone views and the collapsed state were verified without horizontal overflow.
- Some browser sessions emitted non-blocking Streamlit theme-color fallback warnings; appearance and controls were reviewed. No new custom browser script was used to suppress them.
- HTML email preview and mocked transport tests are not proof of Gmail/inbox delivery. No live recipient test was authorized.
- Extraction/generalization limitations remain unchanged: the independent benchmark did not achieve autonomous approvals. A polished interface does not strengthen document authenticity or compliance claims.

## Final measured verification

| Check | Actual result |
|---|---|
| Windows full regression | **377 passed**, 5 existing SWIG warnings, **93% coverage**, 83.12 s |
| Linux Docker full regression, network disabled | **377 passed**, 5 existing SWIG warnings, **93% coverage**, 50.51 s |
| Release baseline | 362 passed, 92% coverage; now **15 additional tests**, +1 percentage point coverage |
| Final CSS/HTML/stage/auth focused checks | **15 passed**, after the last contrast-only CSS adjustment |
| Ruff | Lint and formatting passed; 72 Python files |
| Original fixtures | 13 PDFs / 15 pages, four GSTIN checksums, five contracts, evidence/watermark/hash checks passed |
| Docker | Final image build passed; separate non-root preview healthy, HTTP 200 on port 18507 |
| Browser | Five requested business outcomes, versioning, targeted correction, tracking and auth gates verified; 19 final desktop/phone layout captures had no horizontal overflow |
| Freeze integrity | 287 baseline files checked: all unchanged except the two explicitly authorized UI/email presentation modules; extraction, policy, database and benchmark bytes preserved |
| Secret audit | No findings in 427 candidate files and 439 historical blobs at scan time; no unexpected private file/configured credential in the scoped image check |
| Paid/live services | Zero new live AI requests and zero live email sends |

Suite durations are test-run times, not application processing benchmarks. Evidence: [Windows output](tests-windows.txt), [Linux output](tests-linux.txt), [integrity](integrity.json), [secret scan](security.json), [browser workflows](browser_verification.json), [visual review](visual_review.json).

Review caught and fixed a native-container widget-tree regression, replacement-label punctuation, an initially obscured phone capture, low-contrast status text and the credential-form handoff. Existing tests were not weakened. No remaining functional regression was observed in the final checks; the limitations above still apply.

No hosted CI run, push, master merge or public deployment is claimed for this branch. The original release commit remains intact.
