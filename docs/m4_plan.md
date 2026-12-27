# M4 document-first plan

New contact/upload -> extraction preview -> editable review with source labels ->
explicit confirmation -> existing transactional verification. Cross-document
controls remain independent; same-source autofill comparisons are N/A, never
presented as independent corroboration. Every field's original source and vendor
correction is retained in the audit. Legacy trusted Python form calls stay supported.

Require mobile only in the new portal (old fixtures intentionally omit it).
Indian 10-digit mobiles starting 6–9, with optional +91/91/0091 and common separators,
normalize to +91. Correspondence address remains optional and distinct from
registered address. Company category is selected from the supported canonical scope.

Add preview telemetry, hashed bearer resume credentials and a separate protected
procurement query interface. Vendor retrieval always requires reference+token.
Only the hash of the resume token is stored. Lost tokens require a local trusted
operator; there is no public recovery/search. Dashboard access uses a configured
secret, never the vendor's token. No approval override.

Track latest-status denominators separately from runs. Aggregate actual preview
and verification telemetry without counting linked previews twice. Unknown usage
is unknown, not zero cost. View immutable runs and in-app notifications by
authorized application. Stop at M4; no hosting or infrastructure expansion.

The old UI-specific tests must be migrated to the new two-stage interface;
business/extraction regression expectations remain unchanged.
