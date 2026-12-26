# January 1 delivery gates
- [ ] M1 verify untouched dataset; test A1 and invalid mutations first. Build schemas,
PDF parser, rules, transactional workflow and Streamlit. Check master writes,
rollback, UI and lint; stop for review.
- [ ] M2 evidence-verified fallback and scoped cache; B1 name variants and narrative
bank letter should approve with supported evidence. Live call only with consent.
- [ ] M3 ordered clean DB: A1 approve → B1 approve → C1 pending (PAN_DOCUMENT_MISMATCH,
GSTIN_PAN_DOCUMENT_MISMATCH) → C2 same application v2 corrected PAN only, approve
→ D1 pending SHARED_BANK_ACCOUNT against A1. Expect three masters. Add prohibited
seed, notifications, idempotency and immutable revision tests.
- [ ] M4 dashboard, inbox, resubmit, sample loader and UI rehearsal.
- [ ] M5 CI, Docker health, persistent hosting with approval, monitoring and benchmark.
- [ ] M6 reproduce clean demo and rehearse five minutes without slides.

The full acceptance list extends beyond the explicit M1 stop. Prioritize working
intake and evidence now; defer AI, full exception handling and delivery infrastructure.
Use isolated Python 3.12 rather than changing the system installation.
