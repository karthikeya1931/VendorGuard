# Independent holdout (synthetic)

Five fictional Indian private limited companies (H01-H05), each with three PDFs:
`gst.pdf`, `pan.pdf`, `bank.pdf` under `vendors/<id>/`. Every page is marked synthetic.
All names, identifiers, banks, accounts and contacts are invented and must not be used for anything real.
Reference date: 28 December 2026.

- `inputs.json` - the only file (with the PDFs it lists) to give to the system under test.
- `ground_truth.json` - evaluator only. Keep it, and this folder's notes, away from the system under test.

GSTIN check characters are computed with the usual base-36 weighted algorithm. IFSC and MICR values are
structurally plausible inventions. The documents imitate general document types, not official artwork.
