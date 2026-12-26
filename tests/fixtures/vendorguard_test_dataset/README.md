# VendorGuard dataset V2 — realistic-layout regression fixtures

13 PDFs, 15 pages, four fictional vendors, five workflow executions. All documents remain visibly watermarked, non-official test specimens without authentic emblems, signatures, stamps or payment authority. No actual vendor records were copied. The layouts are inspired by public document field conventions and blank forms:
- GST REG-06 official blank form: https://cbic-gst.gov.in/pdf/24092021-CGST-Rules-2017-Part-B-Forms.pdf#page=35
- Corporate PAN identity field conventions: https://www.incometax.gov.in/iec/foportal/help/how-to-verify-bulk-pan-tan
- E-banking mandate form: https://rsgl.rajasthan.gov.in/Pdf/11202025123547PM1325263.pdf#page=96

V2 preserves every V1 form input, expected normalized extraction and expected decision. The PDF bytes, layout metadata, SHA-256 hashes, visible date formats and page counts have changed. Two GST specimens have an annexure with repeated identity fields. PAN specimens use a compact card-proportioned page. Bank documents include structured and narrative letters and a mandate. Dates display as DD/MM/YYYY, DD-MMM-YYYY, DD.MM.YYYY or DD-MM-YYYY, normalized to ISO in ground truth. No images/scans or OCR requirements.

## Installation

Keep V1 as regression fixtures. Extract this ZIP at tests/fixtures/vendorguard_test_dataset_v2/ (the archive root contains the documents directory). Run python verify_fixtures.py with PyMuPDF installed.

## Execution

A1 approved; B1 approved after appropriate extraction; C1 pending due to PAN mismatch; C2 approved after replacing only the PAN PDF under the same application; D1 pending high-risk shared bank account after A1 approved and persisted. Start each dataset evaluation using an isolated DB. Do not seed from the expected decision labels or use filenames to infer outcomes. SHA-256 cache entries from V1 should not be reused for newly rendered V2 bytes.

The verifier checks fixture integrity, not VendorGuard's actual extraction accuracy or decision performance. The simulated registration and bank identifiers are not verified against live registries.
