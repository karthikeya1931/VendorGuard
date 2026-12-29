# Synthetic demonstration material

Original PDF bytes copied unchanged from tests/fixtures/vendorguard_test_dataset. scenarios.json contains human-demo contact details, ordering and expected outcomes, NEVER production extraction inputs or shortcuts.

Order: A1 APPROVED ? B1 APPROVED if complete grounded AI extraction succeeds ? C1 PENDING (PAN correction) ? C2 APPROVED using C1 reference/token and replacement PAN only ? D1 PENDING / HIGH_RISK_MANUAL_REVIEW. Then enable the explicit fictional exclusion registry and submit A1 as a NEW application: REJECTED. Do not confuse this with modifying the approved A1 history.

Use the minimal vendor contact form and upload each scenario's three PDFs. C2 retains C1's application and replaces only PAN. Keep the reference and private token after submission. Use a clean data/demo.db, LLM_ENABLED=false initially and EMAIL_ENABLED=false. B1 requires separately authorized inference or the clearly labelled historical-live-evidence view described in ../docs/demo_script.md; ordinary offline processing must remain pending when mandatory evidence is unresolved.

The PDF account/tax identifiers are fictional. No real identity or bank ownership verification is implied. Full five-minute script: ../docs/demo_script.md.

## Copyable contacts and source PDFs

| Case | Contact | Email | Mobile | Category | PDFs |
|---|---|---|---|---|---|
| A1 | Demo Contact VG-A | vg-a@vendorguard.example | 9000010101 | Industrial components | [GST](documents/01_happy_path/gst_registration.pdf) / [PAN](documents/01_happy_path/company_pan.pdf) / [BANK](documents/01_happy_path/bank_verification.pdf) |
| B1 | Demo Contact VG-B | vg-b@vendorguard.example | 9000010102 | Industrial components | [GST](documents/02_name_variations/gst_registration.pdf) / [PAN](documents/02_name_variations/company_pan.pdf) / [BANK](documents/02_name_variations/bank_verification.pdf) |
| C1 | Demo Contact VG-C | vg-c@vendorguard.example | 9000010103 | Industrial components | [GST](documents/03_tax_mismatch/gst_registration.pdf) / [PAN](documents/03_tax_mismatch/company_pan.pdf) / [BANK](documents/03_tax_mismatch/bank_verification.pdf) |
| C2 | Demo Contact VG-C | vg-c@vendorguard.example | 9000010103 | Industrial components | [GST](documents/03_tax_mismatch/gst_registration.pdf) / [PAN](documents/03_tax_mismatch/company_pan_corrected.pdf) / [BANK](documents/03_tax_mismatch/bank_verification.pdf) |
| D1 | Demo Contact VG-D | vg-d@vendorguard.example | 9000010105 | Industrial components | [GST](documents/04_shared_bank_account/gst_registration.pdf) / [PAN](documents/04_shared_bank_account/company_pan.pdf) / [BANK](documents/04_shared_bank_account/bank_verification.pdf) |
