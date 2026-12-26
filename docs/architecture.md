# Process and architecture
Vendor → editable form + GST/PAN/bank bytes → completeness → bounded PDF checks
→ classify by content → extract labelled values with page evidence → validate formats
→ reconcile sources → screen master → decide → commit audit and eligible master together
→ display outcome. A technical failure returns no business decision.

Streamlit calls a synchronous Python workflow; callbacks report completed work, not timers.
PyMuPDF sees bytes, never paths or form values. Pydantic preserves strings; raw
evidence stays separate from comparison keys. Pure rules can be tested without UI.
SQLite suits one local instance: short BEGIN IMMEDIATE serializes screening and
insertion, unique GSTIN backs it up. No write lock during parsing. JSON snapshots
keep version-one evidence together; indexed master columns support exact lookup.

Later: ambiguous required fields alone go to a bounded model with verified quotes;
cache evidence, not decisions. AI can interpret prose but cannot approve. This
avoids paying for clear labels and keeps decisions reproducible. Network failure
must leave unknowns pending. No external services in M1.
