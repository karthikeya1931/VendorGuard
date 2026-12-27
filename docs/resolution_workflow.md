# M4 extension: decisions, exceptions and resolution

## Architecture and execution

The existing Python / Streamlit / SQLite / PyMuPDF / Pydantic / RapidFuzz / Groq
stack is unchanged. The LLM extracts grounded facts only; it never decides actions,
approval, rejection, or risk acceptance. No OCR, RAG, new framework or hosted service.

```mermaid
flowchart TD
  A[Contact validation and document-first review] --> B[Versioned extraction cache / bounded semantic fallback]
  B --> C[Current mandatory validation]
  C --> D[SQLite BEGIN IMMEDIATE]
  D --> E[Latest-state and master screening]
  E --> F[Apply authorized scoped reviewer actions]
  F --> G[Derive independent rule-level issues]
  G --> H{Decision precedence}
  H --> I[Confirmed blocking policy: REJECTED]
  H --> J[Any unresolved mandatory issue: PENDING]
  H --> K[All checks passed: APPROVED]
  I --> L[Atomic run / issues / messages / audit]
  J --> L
  K --> L
  L --> M[Commit before UI success or optional SMTP]
```

Responsibilities:

- `schemas.Issue`: typed owner, action, documents/fields, permission flags,
  independent resolution status, vendor and internal explanations.
- `issues.derive`: deterministic rule/evidence-to-action routing.
- `issues.summary`: derives multiple coexisting pending categories; closed outcomes
  expose no corrections/retries.
- `issues.enforce`: server-side field/document/retry permissions, even without UI.
- `issues.latest/persist`: current run retrieval plus immutable per-run issue snapshots
  and append-only lifecycle events. An issue disappears from current actions only
  when current validation resolves it, not merely when a PDF is uploaded.
- `reviewer.inspect/validate/execute/apply`: gated evidence inspection and actions;
  records actor, reason, evidence, policy, based-on run and scope. Credentials are
  checked, never saved in action JSON.
- `workflow.process`: preserves atomic final screening/master insertion, adds
  same-version reruns and optimistic stale-run guards inside the transaction.
- `portal.prepare/retrieve/retry_verification`: token-protected correction preview,
  history and unchanged-input retry; document-first source independence retained.
- `ui.review_queue`: restricted human-review queue and separate service queue.
- `reporting.dashboard`: latest **run** per current version, not an older outcome
  from that version; categories are independent rather than exclusive.

## Complete decision/action matrix

| Condition | Business result | Owner / action | Upload allowed |
|---|---|---|---|
| Every mandatory check passes | APPROVED | None; ordinary submission closed | No |
| Mandatory PDF missing | PENDING | Vendor: upload identified missing PDF | Only affected PDF |
| Wrong recognized document type | PENDING | Vendor: replace incorrect slot; content determines type | Only affected PDF |
| Corrupt, unreadable or encrypted PDF | PENDING | Vendor: provide readable, accessible PDF | Only affected PDF |
| Unsupported scanned / image-only PDF | PENDING | Vendor: text-readable PDF | Only affected PDF |
| Size / page limit exceeded | PENDING | Vendor: compliant PDF | Only affected PDF |
| Required value explicitly stated as not supplied | PENDING | Vendor: complete document | Only affected PDF |
| Parser cannot locate required evidence | PENDING | Human: inspect readable source; not proof of absence | Not initially |
| Clearly attributable PAN conflict under configured GST anchor | PENDING | Vendor: correct company PAN PDF | PAN only |
| GST / bank source shown incorrect by reviewer | PENDING | Vendor: specific reviewer-requested replacement | Requested slot only |
| Expired or invalid applicable GST expiry | PENDING | Vendor: current/consistent GST evidence | GST only |
| Invalid email/mobile or missing contact input | Input error before portal finalization | Vendor: inline field correction | No |
| Legacy persisted invalid contact | PENDING | Vendor: edit affected contact fields | No |
| Equivalent Pvt. Ltd./Private Limited, case, spacing | No blocking discrepancy | Canonical normalization | No |
| Significant legal-name discrepancy | PENDING | Human: identity investigation | Not initially |
| PAN/GST contradiction without established source priority | PENDING | Human: identify incorrect source | Not initially |
| Conflicting banking candidates | PENDING | Human: investigate evidence | Not initially |
| Duplicate approved GSTIN | PENDING | Human: investigate registration; cannot waive unique GST rule | No |
| Same PAN / different GSTIN | PENDING | Human: potentially legitimate registrations | No |
| Shared bank account + IFSC across identities | PENDING | Human: investigate; explicit scoped resolution possible | No |
| Incomplete prohibited-identity evidence | PENDING | Underlying identity evidence remains mandatory | Not automatically |
| Verified PAN/GST partially relates to fictional registry, without exact full identity | PENDING | Human: investigate relationship; scoped resolution of this review flag only | Not initially |
| Exact verified fictional prohibited-registry match | REJECTED | Closed; procurement contact | No |
| Transient timeout, rate limit, provider outage | PENDING + technical incomplete | Bounded automatic retries; then unchanged-input retry | No |
| Invalid API credentials/configuration | PENDING + technical incomplete | Administrator recovery; vendor sees generic unavailability | No |
| Database transaction failure | No newly committed outcome returned | Sanitized separate failure audit, safe retry/retrieval | No automatic reupload |
| Reviewer correction request | PENDING | Vendor: specific fields/document/instructions | Only explicitly requested |
| Reviewer retains pending | PENDING | Human: continue investigation | No new permission |
| Reviewer resolves permitted review flag | Revalidate; APPROVED only if everything passes | Scoped evidence-backed resolution | No new permission |
| Reviewer confirms configured blocking policy | REJECTED | Record reason, evidence, actor, timestamp, policy | No |
| APPROVED / REJECTED reopened by ordinary vendor action | Refused | No appeal/reopen mechanism implemented | No |

Multiple rows can apply. PAN correction and shared-bank review remain independent.
Neither correcting PAN nor accepting a treasury explanation clears the other.
Vendor screens never disclose a peer vendor's identity or banking details.

## Source attribution and limits

`TAX_ANCHOR=gst` is an explicit offline **source-priority policy**, not proof that a
government registration is genuine. It identifies the PAN PDF for correction only
when GST checksum, embedded PAN, declared GST/PAN and exact normalized company
names agree. This preserves C1's specific correction without fixture-name rules.
Set `TAX_ANCHOR=review` for conservative investigation of contradictory tax sources.
The default should be confirmed by a real procurement policy owner before production.
There is no equivalent automatic assumption that an arbitrary GST or bank PDF is
wrong: an authorized reviewer can request that specific replacement after inspection.

Only `SHARED_BANK_ACCOUNT`, `PAN_MULTIPLE_GSTIN` and `PROHIBITED_IDENTITY_REVIEW` flags can be resolved by
reviewers. Identity, tax, extraction, mandatory document and duplicate-GST controls
cannot be waived. A grant binds normalized identity/bank facts, document hashes and
relevant current master/fictional-registry conflicts. Changed evidence or conflicts invalidate it and
restore review. Vendor statements alone cannot resolve risk.

Rejection uses allowlisted `REVIEW_REJECTION_POLICIES`, default fictional internal
exclusion and unsupported company scope. Reviewer authority/evidence is a demo trust
boundary, not automated external verification. Arbitrary policy codes are rejected.

## State and immutable history

| Operation | Application ID | Submitted version | Verification run |
|---|---|---|---|
| Initial verification | New | 1 | New |
| Permitted corrected submission | Same | Increment | New |
| Unchanged processing retry | Same | Same | New |
| Authorized review action | Same | Same | New |
| Replay same submission identifier/payload | Same | Same | Existing result |

PENDING can remain PENDING, approve, or reject after current validation.
APPROVED/REJECTED ordinary vendor transitions are blocked in both portal and workflow.
An identical PDF reupload does not itself resolve a request. A new explicit corrected
submission can retain PENDING; accidental duplicate clicks use the same submission ID.

New `run_issues`, `issue_events`, `review_actions` tables are append-only with SQLite
immutability triggers. Existing run/version/document/notification immutability remains.
`application_versions.run_id` identifies that version's first run; additional run IDs
remain in `runs` and history. Notifications now associate by run, not version alone.

### Migration safety

Initialization creates additive tables, then detects the old unique application/version
constraint on `runs`. A SQLite online backup (including WAL state) is created beside
the DB as `*.before-resolution-migration.db` **before** a transactional rebuild removes
only that constraint. Indexes/triggers are recreated and foreign keys checked before
commit. Old decision JSON, IDs, messages and referenced rows are unchanged. Derived
issue metadata is backfilled separately, without rewriting old decisions. Initialization
is repeatable; keep the backup for recovery. Stop the app before manually restoring it.
Backups contain synthetic application data and inherit local filesystem access limits.

If original bytes are missing, the system cannot silently reprocess or assert stale
evidence remains valid. The current run reports unavailable evidence and asks for
the necessary PDF; valid retained documents still use the extraction cache.

## Manual verification

1. Start Streamlit using the README command. Use a fresh `DB_PATH` for the ordered
   demo; do not erase the existing database. Supply fictional contact information.
2. A1: extract, confirm, approve. Save reference/token. No correction/retry controls.
3. B1: with configured Groq enabled, extract/confirm; normal automated tests instead
   inject grounded provider replies and make no external API calls.
4. C1: expect PENDING and PAN correction only. Track with reference/token, prepare
   correction: only company PAN uploader. Retain GST/bank, upload C2 PAN and confirm.
   Same reference, version 2, APPROVED; earlier decisions/evidence/messages remain.
5. D1 after A1: PENDING under banking review. No upload/correction/retry button.
6. Procurement dashboard: enter local access code. Review queue contains D1, not
   vendor-only C1. Inspect evidence/conflicts and historical runs/messages.
7. Record **retain_pending** with actor/reason; same version, new run and audit entry.
   Request a specific replacement or clarification; only requested vendor controls
   appear. Resolving an allowed bank flag requires evidence and reruns every check.
8. Rejection requires configured policy plus reason/evidence. Closed vendor controls
   disappear. Do not claim this is sanctions screening or fraud detection.
9. Transient/config recovery is tested with injected provider failures, not deliberately
   broken real credentials. Administrator service retry uses retained input and the
   same version. Technical failures never fabricate approval or ask for needless PDFs.

## Remaining limitations / explicit differences

- Local shared procurement code and self-entered reviewer identity, not SSO/RBAC,
  independent four-eyes authorization, MFA, or production audit tamper resistance.
- No real-world KYC, sanctions, bank ownership or government registration checks.
- No OCR or universal layout support. Readable extraction uncertainty requires human
  investigation, and mandatory extraction cannot simply be manually waived.
- No external document-attachment evidence management; reviewer evidence is a text
  reference/justification. No appeal, reopening, background job queue or scheduler.
- Retries are bounded existing provider attempts plus an explicit vendor/admin retry;
  no unbounded automatic polling. Unknown SMTP delivery is not automatically resent.
- The four pending categories coexist; administrator-owned service problems share
  AWAITING_SYSTEM_RETRY but do not expose the vendor Retry button.
- Historical decisions are not recomputed during migration. New metadata describes
  their stored evidence; subsequent permitted operations rerun current rules.
- Normal tests use synthetic data and injected semantic responses. This extension does
  not constitute a new live Groq model-accuracy or email-inbox-delivery benchmark.

See [the execution report](resolution_results.md) for actual test results and changes.
