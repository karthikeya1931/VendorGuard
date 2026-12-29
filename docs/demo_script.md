# Five-minute VendorGuard demonstration

## Prepare before recording

- Use a new `data/demo.db`, not a benchmark database or the mocked verification DB. Preserve any existing DB by choosing a new filename; do not delete historical evidence.
- Start with `LLM_ENABLED=false`, `EMAIL_ENABLED=false`, `DEMO_MODE=true`, a private procurement code, and PORT=8501. Run `python scripts/start.py`.
- Open vendor and procurement tabs. Keep the procurement code off-screen. Use the unchanged PDFs and valid fictional contacts in `../demo-data/scenarios.json`.
- Verify A1 is not already in the new vendor master. Do not preload approvals.
- Pre-open C1's correction PDFs and a private notes field for the application reference/token. Never expose resume tokens in a public recording.
- Prepare this terminal command but execute it only at the fictional-policy step:
  `python scripts/demo_registry.py --db data/demo.db --enable-fictional-exclusion`
- B1 is optional in the main live sequence unless new inference is separately authorized. The default script uses the clearly labelled historical genuine evidence at `b1_live_evidence.json`, not a mocked result. No new paid call was made for release preparation.

## Timed script (5:00 total)

| Time | On-screen action and narration |
|---|---|
| 0:00?0:20 | Vendor portal: ?Procurement needs tax and banking evidence, a clear correction path and an auditable decision. VendorGuard extracts document facts, checks evidence and applies explicit rules.? |
| 0:20?1:05 | Choose synthetic A1 (Asterforge); fill contact details and valid fictional mobile; Extract -> review source facts -> confirm -> APPROVED. Show the committed reference and evidence expander, but keep the private token closed. ?This happy path needs zero model calls.? |
| 1:05?1:30 | Show `b1_live_evidence.json` or the prior genuine B1 report, labelled **Historical real Groq run?not a new request**. Point to narrative account-type evidence, LLM-assisted method and committed approval. ?Fresh live inference requires an enabled provider and authorization; I am not disguising a mock as live.? |
| 1:30?2:40 | New C1 application -> PENDING with targeted PAN request. Save reference/token privately. Track/correct -> authenticate -> replace PAN only with C2 -> confirm -> APPROVED under the same reference, version 2. Show earlier decision remains in history. |
| 2:40?3:15 | New D1 after A1 -> PENDING / HIGH_RISK_MANUAL_REVIEW. Show shared account/IFSC reason and procurement ownership. ?This is review, not automatic fraud rejection; the applicant is not told another vendor's identity.? |
| 3:15?3:45 | Execute the explicit fictional-registry command. Start A1 as a NEW submission -> REJECTED under the synthetic blocking policy. ?Only this declared fictional exclusion is seeded; no fake approval is written. Earlier A1 history is not overwritten.? |
| 3:45?4:25 | Authorized procurement dashboard: show current statuses, run/version history, C1->C2, notifications, actual latency, extraction methods/caches and the review queue. Counts must match persisted records. In-app messages are not claims of delivered email. |
| 4:25?5:00 | Briefly show README architecture. ?PyMuPDF and aliases first, bounded source-grounded Groq when needed, Pydantic/evidence checks, deterministic rules and SQLite transactions. Diverse unseen layouts still failed autonomous approval; this is a synthetic workflow prototype, not authenticity verification or production-ready compliance.? |

Without a new B1 submission, the main live sequence normally creates **four unique applications / five runs / two approved master records** (A1, C1/C2, D1 and rejected resubmitted A1). A fully executed successful B1 adds one application, one run and one approved master. These are expected sequence counts, not a reason to overwrite actual dashboard values.

## Optional newly authorized live B1

Only after explicit inference authorization, enable Groq/20B and start the correct separate configured app session. Use B1's original narrative letter and normal vendor confirmation. Show actual progress, quotations and returned usage. Do not prefill canonical answers or modify evidence checks. A prior success does not guarantee a fresh success. If extraction stays incomplete, show PENDING and explain it rather than editing the result.

If latency threatens five minutes, record the actual B1 request as a separate clearly labelled supplemental clip and keep the main happy path and three edges in the timed sequence. A visible time cut is fine; claiming a stored or mocked response is a new live call is not.

## Alternative recording sequence

Record A1, C1/C2, D1 and fictional rejection first in the clean live app with AI disabled; then dashboard/history and limits. Add a labelled historical-real-evidence B1 segment. If a separately authorized fresh B1 run succeeds, replace only that segment with its actual recorded execution and show its measured metadata. Do not silently splice mocked regression outputs into the UI.

## Verification evidence

`demo_verification.json`: actual workflow/database execution with a **mocked AI test provider**, labelled OFFLINE_MOCKED_AI_NOT_LIVE. Six runs, three approved masters and six notifications were verified; C1/C2 share an ID with versions 1/2. `release_browser_verification.json`: actual offline browser A1 approval and native restart persistence. `b1_live_evidence.json`: read-only excerpt of prior genuine live inference, with source hash. None is a new paid release run.
