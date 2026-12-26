# Offline policy v1 and assumptions
- Require all form fields except phone and trade name. Compare trade if either source provides it.
Email syntax only; optional phone allows + then 7–15 digits. ISO dates only.
- Require three readable, correctly classified PDFs. Missing/conflicting required
evidence blocks approval. MICR, bank PAN/date and GST expiry optional; check supplied dates.
- Corporate PAN: five letters (fourth C), four digits, letter. GSTIN: supported
state 36 only (fixture verifier scope, not a national list), corporate PAN, nonzero
alphanumeric sequence, Z, base-36 check digit. Compare embedded PAN with both sources.
- Match legal names and holder after case, punctuation, spaces and Pvt/Ltd expansion;
never substitute trade or approve on similarity. Compare address, branch, bank,
entity and account type conservatively. Private Limited Company, Regular and Current only.
Incorporation precedes or equals GST start; no future start/issue/incorporation;
expiry cannot precede today or issue.
- Exact digit string account (demo 8–18) and IFSC (four letters, zero, six alphanumerics).
Hold duplicate GSTIN, PAN or full account + IFSC for review, never infer fraud.
- Only complete PASS sets approve. Otherwise pending. Future M3 confirmed
fictional prohibited identity takes precedence as REJECTED. No real KYC.
- Local synthetic data only. No PDF retention; bounded text and form snapshots
including plaintext fictional identifiers remain until local demo DB retirement.
Do not expose this app or reuse this storage design for real records.
