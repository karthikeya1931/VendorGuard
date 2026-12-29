# Independent holdout: per-application failure analysis

All entries are actual committed runs. Expected outcomes and corrective actions were joined only after execution. UNABLE_TO_VERIFY is not a confirmed identity discrepancy. Source rejections are contract failures, not automatically hallucinations.

## deterministic

### H01: actual PENDING, expected APPROVED
Budget-limited: False

- **H01-GST** ? failed; UNCERTAIN; complete=False; missing annotated fields: gstin, legal_name, trade_name, constitution_of_business, registered_address, registration_type, valid_from, issue_date; incorrect non-null fields: none; ambiguity: none.
  - Runtime explanation: Unknown or mixed document type; semantic extraction unavailable (disabled)
- **H01-PAN** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: pan; incorrect non-null fields: none; ambiguity: {'pan': 'invalid source value'}.
  - Runtime explanation: pan: invalid source value
- **H01-BANK** ? deterministic; CONFLICT; complete=False; missing annotated fields: branch_name, pan; incorrect non-null fields: micr; ambiguity: {'branch_name': 'conflicting candidates', 'pan': 'invalid source value'}.
  - Runtime explanation: branch_name: conflicting candidates; pan: invalid source value

Actual non-pass business rules:
- FORM: FAIL ? Missing: branch_name, entity_type, gstin, legal_name, pan, registered_address
- gst_certificate: FAIL ? Unknown or mixed document type; semantic extraction unavailable (disabled)
- pan_document: FAIL ? pan: invalid source value
- bank_verification: FAIL ? branch_name: conflicting candidates; pan: invalid source value
- pan: UNABLE_TO_VERIFY ? pan: [A-Z]{3}C[A-Z][0-9]{4}[A-Z]
- entity_type: UNABLE_TO_VERIFY ? entity_type: private limited company
- GSTIN: UNABLE_TO_VERIFY ? GSTIN summary; detailed jurisdiction/structure/checksum/corporate-PAN checks recorded separately
- GSTIN_STRUCTURE: UNABLE_TO_VERIFY ? GSTIN must have the 15-character registration structure, entity sequence and Z marker.
- GSTIN_JURISDICTION: UNABLE_TO_VERIFY ? GSTIN jurisdiction must be in the documented current Indian GST jurisdiction reference (not foreign/historical/unknown codes).
- GSTIN_CHECKSUM: UNABLE_TO_VERIFY ? GSTIN base-36 check digit must match the preceding fourteen characters.
- GSTIN_EMBEDDED_PAN: UNABLE_TO_VERIFY ? GSTIN embedded PAN must have the corporate-PAN structure with fourth letter C; identity consistency is checked separately.
- REGISTRATION: UNABLE_TO_VERIFY ? Regular GST registration
- REGISTRATION_ELIGIBILITY_REVIEW: UNABLE_TO_VERIFY ? Registration eligibility review required for category: unresolved
- valid_from: UNABLE_TO_VERIFY ? valid_from (ISO date and chronology)
- issue_date: UNABLE_TO_VERIFY ? issue_date (ISO date and chronology)
- GSTIN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form gstin vs gst_certificate gstin
- GST_NAME: UNABLE_TO_VERIFY ? Form legal_name vs gst_certificate legal_name
- ENTITY: UNABLE_TO_VERIFY ? Form entity_type vs gst_certificate constitution_of_business
- ADDRESS: UNABLE_TO_VERIFY ? Form registered_address vs gst_certificate registered_address
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- PAN_NAME: UNABLE_TO_VERIFY ? Form legal_name vs pan_document legal_name
- BANK_HOLDER: UNABLE_TO_VERIFY ? Form legal_name vs bank_verification account_holder_name
- BRANCH_NAME_MATCH: UNABLE_TO_VERIFY ? Form branch_name vs bank_verification branch_name
- GSTIN_FORM_PAN: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs form
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- CROSS_GST_PAN_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs PAN legal name
- CROSS_GST_BANK_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs bank holder
- DUPLICATE_GSTIN: UNABLE_TO_VERIFY ? No separate approved registration with the same GSTIN
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PAN_MULTIPLE_GSTIN: UNABLE_TO_VERIFY ? PAN and GSTIN required for registration relationship check
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['gst_certificate'], fields=[], reupload=False
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['pan'], reupload=False
- bank_verification: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['bank_verification'], fields=['branch_name', 'pan'], reupload=False

Action assessment: Expected approval/no corrective action, but evidence is unresolved; the resulting review/replacement is a false non-approval against the dataset. It may be internally consistent with the accepted evidence, not proof that the source vendor is deficient.

### H02: actual PENDING, expected APPROVED
Budget-limited: False

- **H02-GST** ? deterministic; WRONG_TYPE; complete=False; missing annotated fields: gstin, trade_name, constitution_of_business, registered_address, registration_type, valid_from, issue_date; incorrect non-null fields: legal_name; ambiguity: {'pan': 'missing', 'date_of_incorporation': 'missing'}.
  - Runtime explanation: Wrong document type for required upload slot
- **H02-PAN** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: pan, legal_name, date_of_incorporation; incorrect non-null fields: none; ambiguity: {'pan': 'missing', 'legal_name': 'missing', 'date_of_incorporation': 'missing'}.
  - Runtime explanation: pan: missing; legal_name: missing; date_of_incorporation: missing; semantic extraction unavailable (disabled)
- **H02-BANK** ? failed; UNCERTAIN; complete=False; missing annotated fields: account_holder_name, bank_name, branch_name, account_number, ifsc, account_type, certification_date; incorrect non-null fields: none; ambiguity: none.
  - Runtime explanation: Unknown or mixed document type; semantic extraction unavailable (disabled)

Actual non-pass business rules:
- FORM: FAIL ? Missing: account_holder_name, account_number, account_type, bank_name, branch_name, date_of_incorporation, entity_type, gstin, ifsc, legal_name, pan, registered_address
- gst_certificate: FAIL ? Wrong document type for required upload slot
- pan_document: FAIL ? pan: missing; legal_name: missing; date_of_incorporation: missing; semantic extraction unavailable (disabled)
- bank_verification: FAIL ? Unknown or mixed document type; semantic extraction unavailable (disabled)
- pan: UNABLE_TO_VERIFY ? pan: [A-Z]{3}C[A-Z][0-9]{4}[A-Z]
- ifsc: UNABLE_TO_VERIFY ? ifsc: [A-Z]{4}0[A-Z0-9]{6}
- account_number: UNABLE_TO_VERIFY ? account_number: [0-9]{8,18}
- entity_type: UNABLE_TO_VERIFY ? entity_type: private limited company
- account_type: UNABLE_TO_VERIFY ? account_type: current
- GSTIN: UNABLE_TO_VERIFY ? GSTIN summary; detailed jurisdiction/structure/checksum/corporate-PAN checks recorded separately
- GSTIN_STRUCTURE: UNABLE_TO_VERIFY ? GSTIN must have the 15-character registration structure, entity sequence and Z marker.
- GSTIN_JURISDICTION: UNABLE_TO_VERIFY ? GSTIN jurisdiction must be in the documented current Indian GST jurisdiction reference (not foreign/historical/unknown codes).
- GSTIN_CHECKSUM: UNABLE_TO_VERIFY ? GSTIN base-36 check digit must match the preceding fourteen characters.
- GSTIN_EMBEDDED_PAN: UNABLE_TO_VERIFY ? GSTIN embedded PAN must have the corporate-PAN structure with fourth letter C; identity consistency is checked separately.
- BANKING_ELIGIBILITY_REVIEW: UNABLE_TO_VERIFY ? Banking eligibility review required for account category: unresolved
- REGISTRATION: UNABLE_TO_VERIFY ? Regular GST registration
- REGISTRATION_ELIGIBILITY_REVIEW: UNABLE_TO_VERIFY ? Registration eligibility review required for category: unresolved
- date_of_incorporation: UNABLE_TO_VERIFY ? date_of_incorporation (ISO date and chronology)
- valid_from: UNABLE_TO_VERIFY ? valid_from (ISO date and chronology)
- issue_date: UNABLE_TO_VERIFY ? issue_date (ISO date and chronology)
- GSTIN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form gstin vs gst_certificate gstin
- GST_NAME: UNABLE_TO_VERIFY ? Form legal_name vs gst_certificate legal_name
- ENTITY: UNABLE_TO_VERIFY ? Form entity_type vs gst_certificate constitution_of_business
- ADDRESS: UNABLE_TO_VERIFY ? Form registered_address vs gst_certificate registered_address
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- PAN_NAME: UNABLE_TO_VERIFY ? Form legal_name vs pan_document legal_name
- INCORPORATION: UNABLE_TO_VERIFY ? Form date_of_incorporation vs pan_document date_of_incorporation
- BANK_HOLDER: UNABLE_TO_VERIFY ? Form legal_name vs bank_verification account_holder_name
- ACCOUNT_HOLDER_NAME_MATCH: UNABLE_TO_VERIFY ? Form account_holder_name vs bank_verification account_holder_name
- ACCOUNT_NUMBER_MATCH: UNABLE_TO_VERIFY ? Form account_number vs bank_verification account_number
- BANK_NAME_MATCH: UNABLE_TO_VERIFY ? Form bank_name vs bank_verification bank_name
- BRANCH_NAME_MATCH: UNABLE_TO_VERIFY ? Form branch_name vs bank_verification branch_name
- IFSC_MATCH: UNABLE_TO_VERIFY ? Form ifsc vs bank_verification ifsc
- ACCOUNT_TYPE_MATCH: UNABLE_TO_VERIFY ? Form account_type vs bank_verification account_type
- GSTIN_FORM_PAN: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs form
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- CROSS_GST_PAN_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs PAN legal name
- CROSS_GST_BANK_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs bank holder
- DUPLICATE_GSTIN: UNABLE_TO_VERIFY ? No separate approved registration with the same GSTIN
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PAN_MULTIPLE_GSTIN: UNABLE_TO_VERIFY ? PAN and GSTIN required for registration relationship check
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: VENDOR / REPLACE_DOCUMENT; documents=['gst_certificate'], fields=['pan', 'date_of_incorporation'], reupload=True
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['pan', 'legal_name', 'date_of_incorporation'], reupload=False
- bank_verification: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['bank_verification'], fields=[], reupload=False

Action assessment: Expected approval/no corrective action, but evidence is unresolved; the resulting review/replacement is a false non-approval against the dataset. It may be internally consistent with the accepted evidence, not proof that the source vendor is deficient.

### H03: actual PENDING, expected APPROVED
Budget-limited: False

- **H03-GST** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: valid_from; incorrect non-null fields: none; ambiguity: {'valid_from': 'missing'}.
  - Runtime explanation: valid_from: missing; semantic extraction unavailable (disabled)
- **H03-PAN** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: pan, legal_name, date_of_incorporation; incorrect non-null fields: none; ambiguity: {'pan': 'invalid source value', 'legal_name': 'missing', 'date_of_incorporation': 'invalid source value'}.
  - Runtime explanation: pan: invalid source value; legal_name: missing; date_of_incorporation: invalid source value; semantic extraction unavailable (disabled)
- **H03-BANK** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: account_holder_name, branch_name, account_number, ifsc, account_type, micr, certification_date; incorrect non-null fields: none; ambiguity: {'account_holder_name': 'missing', 'branch_name': 'missing', 'account_number': 'missing', 'ifsc': 'missing', 'account_type': 'missing'}.
  - Runtime explanation: account_holder_name: missing; branch_name: missing; account_number: missing; ifsc: missing; account_type: missing; semantic extraction unavailable (disabled)

Actual non-pass business rules:
- FORM: FAIL ? Missing: account_holder_name, account_number, account_type, branch_name, date_of_incorporation, ifsc
- gst_certificate: FAIL ? valid_from: missing; semantic extraction unavailable (disabled)
- pan_document: FAIL ? pan: invalid source value; legal_name: missing; date_of_incorporation: invalid source value; semantic extraction unavailable (disabled)
- bank_verification: FAIL ? account_holder_name: missing; branch_name: missing; account_number: missing; ifsc: missing; account_type: missing; semantic extraction unavailable (disabled)
- ifsc: UNABLE_TO_VERIFY ? ifsc: [A-Z]{4}0[A-Z0-9]{6}
- account_number: UNABLE_TO_VERIFY ? account_number: [0-9]{8,18}
- account_type: UNABLE_TO_VERIFY ? account_type: current
- BANKING_ELIGIBILITY_REVIEW: UNABLE_TO_VERIFY ? Banking eligibility review required for account category: unresolved
- date_of_incorporation: UNABLE_TO_VERIFY ? date_of_incorporation (ISO date and chronology)
- valid_from: UNABLE_TO_VERIFY ? valid_from (ISO date and chronology)
- issue_date: UNABLE_TO_VERIFY ? issue_date (ISO date and chronology)
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- PAN_NAME: UNABLE_TO_VERIFY ? Form legal_name vs pan_document legal_name
- INCORPORATION: UNABLE_TO_VERIFY ? Form date_of_incorporation vs pan_document date_of_incorporation
- BANK_HOLDER: UNABLE_TO_VERIFY ? Form legal_name vs bank_verification account_holder_name
- ACCOUNT_HOLDER_NAME_MATCH: UNABLE_TO_VERIFY ? Form account_holder_name vs bank_verification account_holder_name
- ACCOUNT_NUMBER_MATCH: UNABLE_TO_VERIFY ? Form account_number vs bank_verification account_number
- BRANCH_NAME_MATCH: UNABLE_TO_VERIFY ? Form branch_name vs bank_verification branch_name
- IFSC_MATCH: UNABLE_TO_VERIFY ? Form ifsc vs bank_verification ifsc
- ACCOUNT_TYPE_MATCH: UNABLE_TO_VERIFY ? Form account_type vs bank_verification account_type
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- CROSS_GST_PAN_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs PAN legal name
- CROSS_GST_BANK_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs bank holder
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['gst_certificate'], fields=['valid_from'], reupload=False
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['pan', 'legal_name', 'date_of_incorporation'], reupload=False
- bank_verification: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['bank_verification'], fields=['account_holder_name', 'branch_name', 'account_number', 'ifsc', 'account_type'], reupload=False

Action assessment: Expected approval/no corrective action, but evidence is unresolved; the resulting review/replacement is a false non-approval against the dataset. It may be internally consistent with the accepted evidence, not proof that the source vendor is deficient.

### H04: actual PENDING, expected APPROVED
Budget-limited: False

- **H04-GST** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: gstin; incorrect non-null fields: none; ambiguity: {'gstin': 'invalid source value'}.
  - Runtime explanation: gstin: invalid source value
- **H04-PAN** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: pan; incorrect non-null fields: none; ambiguity: {'pan': 'invalid source value'}.
  - Runtime explanation: pan: invalid source value
- **H04-BANK** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: account_holder_name, certification_date; incorrect non-null fields: branch_name; ambiguity: {'account_holder_name': 'missing', 'certification_date': 'invalid source value'}.
  - Runtime explanation: account_holder_name: missing; certification_date: invalid source value; semantic extraction unavailable (disabled)

Actual non-pass business rules:
- FORM: FAIL ? Missing: account_holder_name, gstin, pan
- gst_certificate: FAIL ? gstin: invalid source value
- pan_document: FAIL ? pan: invalid source value
- bank_verification: FAIL ? account_holder_name: missing; certification_date: invalid source value; semantic extraction unavailable (disabled)
- pan: UNABLE_TO_VERIFY ? pan: [A-Z]{3}C[A-Z][0-9]{4}[A-Z]
- GSTIN: UNABLE_TO_VERIFY ? GSTIN summary; detailed jurisdiction/structure/checksum/corporate-PAN checks recorded separately
- GSTIN_STRUCTURE: UNABLE_TO_VERIFY ? GSTIN must have the 15-character registration structure, entity sequence and Z marker.
- GSTIN_JURISDICTION: UNABLE_TO_VERIFY ? GSTIN jurisdiction must be in the documented current Indian GST jurisdiction reference (not foreign/historical/unknown codes).
- GSTIN_CHECKSUM: UNABLE_TO_VERIFY ? GSTIN base-36 check digit must match the preceding fourteen characters.
- GSTIN_EMBEDDED_PAN: UNABLE_TO_VERIFY ? GSTIN embedded PAN must have the corporate-PAN structure with fourth letter C; identity consistency is checked separately.
- GSTIN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form gstin vs gst_certificate gstin
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- BANK_HOLDER: UNABLE_TO_VERIFY ? Form legal_name vs bank_verification account_holder_name
- ACCOUNT_HOLDER_NAME_MATCH: UNABLE_TO_VERIFY ? Form account_holder_name vs bank_verification account_holder_name
- GSTIN_FORM_PAN: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs form
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- CROSS_GST_BANK_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs bank holder
- DUPLICATE_GSTIN: UNABLE_TO_VERIFY ? No separate approved registration with the same GSTIN
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PAN_MULTIPLE_GSTIN: UNABLE_TO_VERIFY ? PAN and GSTIN required for registration relationship check
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['gst_certificate'], fields=['gstin'], reupload=False
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['pan'], reupload=False
- bank_verification: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['bank_verification'], fields=['account_holder_name', 'certification_date'], reupload=False

Action assessment: Expected approval/no corrective action, but evidence is unresolved; the resulting review/replacement is a false non-approval against the dataset. It may be internally consistent with the accepted evidence, not proof that the source vendor is deficient.

### H05: actual PENDING, expected PENDING
Budget-limited: False

- **H05-GST** ? deterministic; CONFLICT; complete=False; missing annotated fields: legal_name, trade_name, valid_from, issue_date; incorrect non-null fields: none; ambiguity: {'legal_name': 'conflicting candidates', 'valid_from': 'missing', 'issue_date': 'missing'}.
  - Runtime explanation: legal_name: conflicting candidates; valid_from: missing; issue_date: missing
- **H05-PAN** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: pan; incorrect non-null fields: none; ambiguity: {'pan': 'invalid source value'}.
  - Runtime explanation: pan: invalid source value
- **H05-BANK** ? deterministic; CONFLICT; complete=False; missing annotated fields: branch_name, certification_date; incorrect non-null fields: none; ambiguity: {'branch_name': 'conflicting candidates', 'certification_date': 'invalid source value', 'account_number': 'conflicting candidates'}.
  - Runtime explanation: branch_name: conflicting candidates; certification_date: invalid source value; account_number: conflicting candidates

Actual non-pass business rules:
- FORM: FAIL ? Missing: account_number, branch_name, legal_name
- gst_certificate: FAIL ? legal_name: conflicting candidates; valid_from: missing; issue_date: missing
- pan_document: FAIL ? pan: invalid source value
- bank_verification: FAIL ? branch_name: conflicting candidates; certification_date: invalid source value; account_number: conflicting candidates
- account_number: UNABLE_TO_VERIFY ? account_number: [0-9]{8,18}
- valid_from: UNABLE_TO_VERIFY ? valid_from (ISO date and chronology)
- issue_date: UNABLE_TO_VERIFY ? issue_date (ISO date and chronology)
- GST_NAME: UNABLE_TO_VERIFY ? Form legal_name vs gst_certificate legal_name
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- PAN_NAME: UNABLE_TO_VERIFY ? Form legal_name vs pan_document legal_name
- BANK_HOLDER: UNABLE_TO_VERIFY ? Form legal_name vs bank_verification account_holder_name
- ACCOUNT_NUMBER_MATCH: UNABLE_TO_VERIFY ? Form account_number vs bank_verification account_number
- BRANCH_NAME_MATCH: UNABLE_TO_VERIFY ? Form branch_name vs bank_verification branch_name
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- CROSS_GST_PAN_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs PAN legal name
- CROSS_GST_BANK_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs bank holder
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['gst_certificate'], fields=['legal_name', 'valid_from', 'issue_date'], reupload=False
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['pan'], reupload=False
- bank_verification: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['bank_verification'], fields=['branch_name', 'certification_date', 'account_number'], reupload=False

Action assessment: Expected account-number review is correctly routed to a procurement reviewer, with the bank document and account_number field identified and no automatic reupload. Actual bank contact or resolution was not performed. Additional false conflicts remain visible in the document list.

## cold

### H01: actual PENDING, expected APPROVED
Budget-limited: False

- **H01-GST** ? llm-assisted; UNCERTAIN; complete=False; missing annotated fields: gstin, trade_name; incorrect non-null fields: none; ambiguity: {'gstin': 'missing'}.
  - Runtime explanation: gstin: missing
  - Rejected claim: {'field': 'gstin', 'stage': 'source_evidence_validation', 'reason': 'UNSUPPORTED_ROLE_OR_INJECTION_CONTEXT'}
- **H01-PAN** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: pan; incorrect non-null fields: none; ambiguity: {'pan': 'invalid source value'}.
  - Runtime explanation: pan: invalid source value
- **H01-BANK** ? deterministic; CONFLICT; complete=False; missing annotated fields: branch_name, pan; incorrect non-null fields: micr; ambiguity: {'branch_name': 'conflicting candidates', 'pan': 'invalid source value'}.
  - Runtime explanation: branch_name: conflicting candidates; pan: invalid source value

Actual non-pass business rules:
- FORM: FAIL ? Missing: branch_name, gstin, pan
- gst_certificate: FAIL ? gstin: missing
- pan_document: FAIL ? pan: invalid source value
- bank_verification: FAIL ? branch_name: conflicting candidates; pan: invalid source value
- pan: UNABLE_TO_VERIFY ? pan: [A-Z]{3}C[A-Z][0-9]{4}[A-Z]
- GSTIN: UNABLE_TO_VERIFY ? GSTIN summary; detailed jurisdiction/structure/checksum/corporate-PAN checks recorded separately
- GSTIN_STRUCTURE: UNABLE_TO_VERIFY ? GSTIN must have the 15-character registration structure, entity sequence and Z marker.
- GSTIN_JURISDICTION: UNABLE_TO_VERIFY ? GSTIN jurisdiction must be in the documented current Indian GST jurisdiction reference (not foreign/historical/unknown codes).
- GSTIN_CHECKSUM: UNABLE_TO_VERIFY ? GSTIN base-36 check digit must match the preceding fourteen characters.
- GSTIN_EMBEDDED_PAN: UNABLE_TO_VERIFY ? GSTIN embedded PAN must have the corporate-PAN structure with fourth letter C; identity consistency is checked separately.
- GSTIN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form gstin vs gst_certificate gstin
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- BRANCH_NAME_MATCH: UNABLE_TO_VERIFY ? Form branch_name vs bank_verification branch_name
- GSTIN_FORM_PAN: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs form
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- DUPLICATE_GSTIN: UNABLE_TO_VERIFY ? No separate approved registration with the same GSTIN
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PAN_MULTIPLE_GSTIN: UNABLE_TO_VERIFY ? PAN and GSTIN required for registration relationship check
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['gst_certificate'], fields=['gstin'], reupload=False
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['pan'], reupload=False
- bank_verification: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['bank_verification'], fields=['branch_name', 'pan'], reupload=False

Action assessment: Expected approval/no corrective action, but evidence is unresolved; the resulting review/replacement is a false non-approval against the dataset. It may be internally consistent with the accepted evidence, not proof that the source vendor is deficient.

### H02: actual PENDING, expected APPROVED
Budget-limited: False

- **H02-GST** ? deterministic; WRONG_TYPE; complete=False; missing annotated fields: gstin, trade_name, constitution_of_business, registered_address, registration_type, valid_from, issue_date; incorrect non-null fields: legal_name; ambiguity: {'pan': 'missing', 'date_of_incorporation': 'missing'}.
  - Runtime explanation: Wrong document type for required upload slot
- **H02-PAN** ? llm-assisted; UNCERTAIN; complete=False; missing annotated fields: legal_name, date_of_incorporation; incorrect non-null fields: none; ambiguity: {'legal_name': 'missing', 'date_of_incorporation': 'missing'}.
  - Runtime explanation: legal_name: missing; date_of_incorporation: missing
  - Rejected claim: {'field': 'date_of_incorporation', 'stage': 'source_evidence_validation', 'reason': 'UNSUPPORTED_ROLE_OR_INJECTION_CONTEXT'}
  - Rejected claim: {'field': 'legal_name', 'stage': 'source_evidence_validation', 'reason': 'UNSUPPORTED_ROLE_OR_INJECTION_CONTEXT'}
- **H02-BANK** ? llm-assisted; UNCERTAIN; complete=False; missing annotated fields: account_holder_name, branch_name, account_number, ifsc, account_type, certification_date; incorrect non-null fields: none; ambiguity: {'account_holder_name': 'missing', 'branch_name': 'missing', 'account_number': 'missing', 'ifsc': 'missing', 'account_type': 'missing'}.
  - Runtime explanation: account_holder_name: missing; branch_name: missing; account_number: missing; ifsc: missing; account_type: missing
  - Rejected claim: {'field': 'account_holder_name', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
  - Rejected claim: {'field': 'account_number', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
  - Rejected claim: {'field': 'account_type', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
  - Rejected claim: {'field': 'branch_name', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
  - Rejected claim: {'field': 'ifsc', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}

Actual non-pass business rules:
- FORM: FAIL ? Missing: account_holder_name, account_number, account_type, branch_name, date_of_incorporation, entity_type, gstin, ifsc, legal_name, registered_address
- gst_certificate: FAIL ? Wrong document type for required upload slot
- pan_document: FAIL ? legal_name: missing; date_of_incorporation: missing
- bank_verification: FAIL ? account_holder_name: missing; branch_name: missing; account_number: missing; ifsc: missing; account_type: missing
- ifsc: UNABLE_TO_VERIFY ? ifsc: [A-Z]{4}0[A-Z0-9]{6}
- account_number: UNABLE_TO_VERIFY ? account_number: [0-9]{8,18}
- entity_type: UNABLE_TO_VERIFY ? entity_type: private limited company
- account_type: UNABLE_TO_VERIFY ? account_type: current
- GSTIN: UNABLE_TO_VERIFY ? GSTIN summary; detailed jurisdiction/structure/checksum/corporate-PAN checks recorded separately
- GSTIN_STRUCTURE: UNABLE_TO_VERIFY ? GSTIN must have the 15-character registration structure, entity sequence and Z marker.
- GSTIN_JURISDICTION: UNABLE_TO_VERIFY ? GSTIN jurisdiction must be in the documented current Indian GST jurisdiction reference (not foreign/historical/unknown codes).
- GSTIN_CHECKSUM: UNABLE_TO_VERIFY ? GSTIN base-36 check digit must match the preceding fourteen characters.
- GSTIN_EMBEDDED_PAN: UNABLE_TO_VERIFY ? GSTIN embedded PAN must have the corporate-PAN structure with fourth letter C; identity consistency is checked separately.
- BANKING_ELIGIBILITY_REVIEW: UNABLE_TO_VERIFY ? Banking eligibility review required for account category: unresolved
- REGISTRATION: UNABLE_TO_VERIFY ? Regular GST registration
- REGISTRATION_ELIGIBILITY_REVIEW: UNABLE_TO_VERIFY ? Registration eligibility review required for category: unresolved
- date_of_incorporation: UNABLE_TO_VERIFY ? date_of_incorporation (ISO date and chronology)
- valid_from: UNABLE_TO_VERIFY ? valid_from (ISO date and chronology)
- issue_date: UNABLE_TO_VERIFY ? issue_date (ISO date and chronology)
- GSTIN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form gstin vs gst_certificate gstin
- GST_NAME: UNABLE_TO_VERIFY ? Form legal_name vs gst_certificate legal_name
- ENTITY: UNABLE_TO_VERIFY ? Form entity_type vs gst_certificate constitution_of_business
- ADDRESS: UNABLE_TO_VERIFY ? Form registered_address vs gst_certificate registered_address
- PAN_NAME: UNABLE_TO_VERIFY ? Form legal_name vs pan_document legal_name
- INCORPORATION: UNABLE_TO_VERIFY ? Form date_of_incorporation vs pan_document date_of_incorporation
- BANK_HOLDER: UNABLE_TO_VERIFY ? Form legal_name vs bank_verification account_holder_name
- ACCOUNT_HOLDER_NAME_MATCH: UNABLE_TO_VERIFY ? Form account_holder_name vs bank_verification account_holder_name
- ACCOUNT_NUMBER_MATCH: UNABLE_TO_VERIFY ? Form account_number vs bank_verification account_number
- BRANCH_NAME_MATCH: UNABLE_TO_VERIFY ? Form branch_name vs bank_verification branch_name
- IFSC_MATCH: UNABLE_TO_VERIFY ? Form ifsc vs bank_verification ifsc
- ACCOUNT_TYPE_MATCH: UNABLE_TO_VERIFY ? Form account_type vs bank_verification account_type
- GSTIN_FORM_PAN: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs form
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- CROSS_GST_PAN_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs PAN legal name
- CROSS_GST_BANK_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs bank holder
- DUPLICATE_GSTIN: UNABLE_TO_VERIFY ? No separate approved registration with the same GSTIN
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PAN_MULTIPLE_GSTIN: UNABLE_TO_VERIFY ? PAN and GSTIN required for registration relationship check
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: VENDOR / REPLACE_DOCUMENT; documents=['gst_certificate'], fields=['pan', 'date_of_incorporation'], reupload=True
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['legal_name', 'date_of_incorporation'], reupload=False
- bank_verification: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['bank_verification'], fields=['account_holder_name', 'branch_name', 'account_number', 'ifsc', 'account_type'], reupload=False

Action assessment: Expected approval/no corrective action, but evidence is unresolved; the resulting review/replacement is a false non-approval against the dataset. It may be internally consistent with the accepted evidence, not proof that the source vendor is deficient.

### H03: actual PENDING, expected APPROVED
Budget-limited: False

- **H03-GST** ? llm-assisted; no technical failure classification; complete=True; missing annotated fields: none; incorrect non-null fields: none; ambiguity: none.
- **H03-PAN** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: pan, legal_name, date_of_incorporation; incorrect non-null fields: none; ambiguity: {'pan': 'invalid source value', 'legal_name': 'missing', 'date_of_incorporation': 'invalid source value'}.
  - Runtime explanation: pan: invalid source value; legal_name: missing; date_of_incorporation: invalid source value
  - Rejected claim: {'field': 'pan', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
  - Rejected claim: {'field': 'legal_name', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
  - Rejected claim: {'field': 'date_of_incorporation', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
- **H03-BANK** ? llm-assisted; UNCERTAIN; complete=False; missing annotated fields: account_holder_name, micr, certification_date; incorrect non-null fields: branch_name; ambiguity: {'account_holder_name': 'missing'}.
  - Runtime explanation: account_holder_name: missing
  - Rejected claim: {'field': 'account_holder_name', 'stage': 'source_evidence_validation', 'reason': 'UNSUPPORTED_ROLE_OR_INJECTION_CONTEXT'}

Actual non-pass business rules:
- FORM: FAIL ? Missing: account_holder_name, date_of_incorporation
- pan_document: FAIL ? pan: invalid source value; legal_name: missing; date_of_incorporation: invalid source value
- bank_verification: FAIL ? account_holder_name: missing
- date_of_incorporation: UNABLE_TO_VERIFY ? date_of_incorporation (ISO date and chronology)
- valid_from: UNABLE_TO_VERIFY ? valid_from (ISO date and chronology)
- issue_date: UNABLE_TO_VERIFY ? issue_date (ISO date and chronology)
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- PAN_NAME: UNABLE_TO_VERIFY ? Form legal_name vs pan_document legal_name
- INCORPORATION: UNABLE_TO_VERIFY ? Form date_of_incorporation vs pan_document date_of_incorporation
- BANK_HOLDER: UNABLE_TO_VERIFY ? Form legal_name vs bank_verification account_holder_name
- ACCOUNT_HOLDER_NAME_MATCH: UNABLE_TO_VERIFY ? Form account_holder_name vs bank_verification account_holder_name
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- CROSS_GST_PAN_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs PAN legal name
- CROSS_GST_BANK_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs bank holder
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['pan', 'legal_name', 'date_of_incorporation'], reupload=False
- bank_verification: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['bank_verification'], fields=['account_holder_name'], reupload=False

Action assessment: Expected approval/no corrective action, but evidence is unresolved; the resulting review/replacement is a false non-approval against the dataset. It may be internally consistent with the accepted evidence, not proof that the source vendor is deficient.

### H04: actual PENDING, expected APPROVED
Budget-limited: False

- **H04-GST** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: gstin; incorrect non-null fields: none; ambiguity: {'gstin': 'invalid source value'}.
  - Runtime explanation: gstin: invalid source value
- **H04-PAN** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: pan; incorrect non-null fields: none; ambiguity: {'pan': 'invalid source value'}.
  - Runtime explanation: pan: invalid source value
- **H04-BANK** ? llm-assisted; UNCERTAIN; complete=False; missing annotated fields: certification_date; incorrect non-null fields: branch_name; ambiguity: {'certification_date': 'invalid source value'}.
  - Runtime explanation: certification_date: invalid source value
  - Rejected claim: {'field': 'certification_date', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}

Actual non-pass business rules:
- FORM: FAIL ? Missing: gstin, pan
- gst_certificate: FAIL ? gstin: invalid source value
- pan_document: FAIL ? pan: invalid source value
- bank_verification: FAIL ? certification_date: invalid source value
- pan: UNABLE_TO_VERIFY ? pan: [A-Z]{3}C[A-Z][0-9]{4}[A-Z]
- GSTIN: UNABLE_TO_VERIFY ? GSTIN summary; detailed jurisdiction/structure/checksum/corporate-PAN checks recorded separately
- GSTIN_STRUCTURE: UNABLE_TO_VERIFY ? GSTIN must have the 15-character registration structure, entity sequence and Z marker.
- GSTIN_JURISDICTION: UNABLE_TO_VERIFY ? GSTIN jurisdiction must be in the documented current Indian GST jurisdiction reference (not foreign/historical/unknown codes).
- GSTIN_CHECKSUM: UNABLE_TO_VERIFY ? GSTIN base-36 check digit must match the preceding fourteen characters.
- GSTIN_EMBEDDED_PAN: UNABLE_TO_VERIFY ? GSTIN embedded PAN must have the corporate-PAN structure with fourth letter C; identity consistency is checked separately.
- GSTIN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form gstin vs gst_certificate gstin
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- GSTIN_FORM_PAN: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs form
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- DUPLICATE_GSTIN: UNABLE_TO_VERIFY ? No separate approved registration with the same GSTIN
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PAN_MULTIPLE_GSTIN: UNABLE_TO_VERIFY ? PAN and GSTIN required for registration relationship check
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['gst_certificate'], fields=['gstin'], reupload=False
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['pan'], reupload=False
- bank_verification: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['bank_verification'], fields=['certification_date'], reupload=False

Action assessment: Expected approval/no corrective action, but evidence is unresolved; the resulting review/replacement is a false non-approval against the dataset. It may be internally consistent with the accepted evidence, not proof that the source vendor is deficient.

### H05: actual PENDING, expected PENDING
Budget-limited: False

- **H05-GST** ? deterministic; CONFLICT; complete=False; missing annotated fields: legal_name, trade_name, valid_from, issue_date; incorrect non-null fields: none; ambiguity: {'legal_name': 'conflicting candidates', 'valid_from': 'missing', 'issue_date': 'missing'}.
  - Runtime explanation: legal_name: conflicting candidates; valid_from: missing; issue_date: missing
- **H05-PAN** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: pan; incorrect non-null fields: none; ambiguity: {'pan': 'invalid source value'}.
  - Runtime explanation: pan: invalid source value
- **H05-BANK** ? deterministic; CONFLICT; complete=False; missing annotated fields: branch_name, certification_date; incorrect non-null fields: none; ambiguity: {'branch_name': 'conflicting candidates', 'certification_date': 'invalid source value', 'account_number': 'conflicting candidates'}.
  - Runtime explanation: branch_name: conflicting candidates; certification_date: invalid source value; account_number: conflicting candidates

Actual non-pass business rules:
- FORM: FAIL ? Missing: account_number, branch_name, legal_name
- gst_certificate: FAIL ? legal_name: conflicting candidates; valid_from: missing; issue_date: missing
- pan_document: FAIL ? pan: invalid source value
- bank_verification: FAIL ? branch_name: conflicting candidates; certification_date: invalid source value; account_number: conflicting candidates
- account_number: UNABLE_TO_VERIFY ? account_number: [0-9]{8,18}
- valid_from: UNABLE_TO_VERIFY ? valid_from (ISO date and chronology)
- issue_date: UNABLE_TO_VERIFY ? issue_date (ISO date and chronology)
- GST_NAME: UNABLE_TO_VERIFY ? Form legal_name vs gst_certificate legal_name
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- PAN_NAME: UNABLE_TO_VERIFY ? Form legal_name vs pan_document legal_name
- BANK_HOLDER: UNABLE_TO_VERIFY ? Form legal_name vs bank_verification account_holder_name
- ACCOUNT_NUMBER_MATCH: UNABLE_TO_VERIFY ? Form account_number vs bank_verification account_number
- BRANCH_NAME_MATCH: UNABLE_TO_VERIFY ? Form branch_name vs bank_verification branch_name
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- CROSS_GST_PAN_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs PAN legal name
- CROSS_GST_BANK_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs bank holder
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['gst_certificate'], fields=['legal_name', 'valid_from', 'issue_date'], reupload=False
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['pan'], reupload=False
- bank_verification: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['bank_verification'], fields=['branch_name', 'certification_date', 'account_number'], reupload=False

Action assessment: Expected account-number review is correctly routed to a procurement reviewer, with the bank document and account_number field identified and no automatic reupload. Actual bank contact or resolution was not performed. Additional false conflicts remain visible in the document list.

## warm

### H01: actual PENDING, expected APPROVED
Budget-limited: True

- **H01-GST** ? llm-assisted; TRANSIENT; complete=False; missing annotated fields: gstin, trade_name; incorrect non-null fields: none; ambiguity: {'gstin': 'missing'}.
  - Runtime explanation: gstin: missing; provider timeout or connection failure
  - Rejected claim: {'field': 'gstin', 'stage': 'source_evidence_validation', 'reason': 'UNSUPPORTED_ROLE_OR_INJECTION_CONTEXT'}
- **H01-PAN** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: pan; incorrect non-null fields: none; ambiguity: {'pan': 'invalid source value'}.
  - Runtime explanation: pan: invalid source value
- **H01-BANK** ? deterministic; CONFLICT; complete=False; missing annotated fields: branch_name, pan; incorrect non-null fields: micr; ambiguity: {'branch_name': 'conflicting candidates', 'pan': 'invalid source value'}.
  - Runtime explanation: branch_name: conflicting candidates; pan: invalid source value

Actual non-pass business rules:
- FORM: FAIL ? Missing: branch_name, gstin, pan
- gst_certificate: FAIL ? gstin: missing; provider timeout or connection failure
- pan_document: FAIL ? pan: invalid source value
- bank_verification: FAIL ? branch_name: conflicting candidates; pan: invalid source value
- pan: UNABLE_TO_VERIFY ? pan: [A-Z]{3}C[A-Z][0-9]{4}[A-Z]
- GSTIN: UNABLE_TO_VERIFY ? GSTIN summary; detailed jurisdiction/structure/checksum/corporate-PAN checks recorded separately
- GSTIN_STRUCTURE: UNABLE_TO_VERIFY ? GSTIN must have the 15-character registration structure, entity sequence and Z marker.
- GSTIN_JURISDICTION: UNABLE_TO_VERIFY ? GSTIN jurisdiction must be in the documented current Indian GST jurisdiction reference (not foreign/historical/unknown codes).
- GSTIN_CHECKSUM: UNABLE_TO_VERIFY ? GSTIN base-36 check digit must match the preceding fourteen characters.
- GSTIN_EMBEDDED_PAN: UNABLE_TO_VERIFY ? GSTIN embedded PAN must have the corporate-PAN structure with fourth letter C; identity consistency is checked separately.
- GSTIN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form gstin vs gst_certificate gstin
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- BRANCH_NAME_MATCH: UNABLE_TO_VERIFY ? Form branch_name vs bank_verification branch_name
- GSTIN_FORM_PAN: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs form
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- DUPLICATE_GSTIN: UNABLE_TO_VERIFY ? No separate approved registration with the same GSTIN
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PAN_MULTIPLE_GSTIN: UNABLE_TO_VERIFY ? PAN and GSTIN required for registration relationship check
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: SYSTEM / RETRY_PROCESSING; documents=['gst_certificate'], fields=[], reupload=False
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['pan'], reupload=False
- bank_verification: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['bank_verification'], fields=['branch_name', 'pan'], reupload=False

Action assessment: Expected approval/no corrective action, but evidence is unresolved; the resulting review/replacement is a false non-approval against the dataset. It may be internally consistent with the accepted evidence, not proof that the source vendor is deficient.

### H02: actual PENDING, expected APPROVED
Budget-limited: True

- **H02-GST** ? deterministic; WRONG_TYPE; complete=False; missing annotated fields: gstin, trade_name, constitution_of_business, registered_address, registration_type, valid_from, issue_date; incorrect non-null fields: legal_name; ambiguity: {'pan': 'missing', 'date_of_incorporation': 'missing'}.
  - Runtime explanation: Wrong document type for required upload slot
- **H02-PAN** ? llm-assisted; TRANSIENT; complete=False; missing annotated fields: legal_name, date_of_incorporation; incorrect non-null fields: none; ambiguity: {'legal_name': 'missing', 'date_of_incorporation': 'missing'}.
  - Runtime explanation: legal_name: missing; date_of_incorporation: missing; provider timeout or connection failure
  - Rejected claim: {'field': 'date_of_incorporation', 'stage': 'source_evidence_validation', 'reason': 'UNSUPPORTED_ROLE_OR_INJECTION_CONTEXT'}
  - Rejected claim: {'field': 'legal_name', 'stage': 'source_evidence_validation', 'reason': 'UNSUPPORTED_ROLE_OR_INJECTION_CONTEXT'}
- **H02-BANK** ? llm-assisted; TRANSIENT; complete=False; missing annotated fields: account_holder_name, branch_name, account_number, ifsc, account_type, certification_date; incorrect non-null fields: none; ambiguity: {'account_holder_name': 'missing', 'branch_name': 'missing', 'account_number': 'missing', 'ifsc': 'missing', 'account_type': 'missing'}.
  - Runtime explanation: account_holder_name: missing; branch_name: missing; account_number: missing; ifsc: missing; account_type: missing; provider timeout or connection failure
  - Rejected claim: {'field': 'account_holder_name', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
  - Rejected claim: {'field': 'account_number', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
  - Rejected claim: {'field': 'account_type', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
  - Rejected claim: {'field': 'branch_name', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
  - Rejected claim: {'field': 'ifsc', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}

Actual non-pass business rules:
- FORM: FAIL ? Missing: account_holder_name, account_number, account_type, branch_name, date_of_incorporation, entity_type, gstin, ifsc, legal_name, registered_address
- gst_certificate: FAIL ? Wrong document type for required upload slot
- pan_document: FAIL ? legal_name: missing; date_of_incorporation: missing; provider timeout or connection failure
- bank_verification: FAIL ? account_holder_name: missing; branch_name: missing; account_number: missing; ifsc: missing; account_type: missing; provider timeout or connection failure
- ifsc: UNABLE_TO_VERIFY ? ifsc: [A-Z]{4}0[A-Z0-9]{6}
- account_number: UNABLE_TO_VERIFY ? account_number: [0-9]{8,18}
- entity_type: UNABLE_TO_VERIFY ? entity_type: private limited company
- account_type: UNABLE_TO_VERIFY ? account_type: current
- GSTIN: UNABLE_TO_VERIFY ? GSTIN summary; detailed jurisdiction/structure/checksum/corporate-PAN checks recorded separately
- GSTIN_STRUCTURE: UNABLE_TO_VERIFY ? GSTIN must have the 15-character registration structure, entity sequence and Z marker.
- GSTIN_JURISDICTION: UNABLE_TO_VERIFY ? GSTIN jurisdiction must be in the documented current Indian GST jurisdiction reference (not foreign/historical/unknown codes).
- GSTIN_CHECKSUM: UNABLE_TO_VERIFY ? GSTIN base-36 check digit must match the preceding fourteen characters.
- GSTIN_EMBEDDED_PAN: UNABLE_TO_VERIFY ? GSTIN embedded PAN must have the corporate-PAN structure with fourth letter C; identity consistency is checked separately.
- BANKING_ELIGIBILITY_REVIEW: UNABLE_TO_VERIFY ? Banking eligibility review required for account category: unresolved
- REGISTRATION: UNABLE_TO_VERIFY ? Regular GST registration
- REGISTRATION_ELIGIBILITY_REVIEW: UNABLE_TO_VERIFY ? Registration eligibility review required for category: unresolved
- date_of_incorporation: UNABLE_TO_VERIFY ? date_of_incorporation (ISO date and chronology)
- valid_from: UNABLE_TO_VERIFY ? valid_from (ISO date and chronology)
- issue_date: UNABLE_TO_VERIFY ? issue_date (ISO date and chronology)
- GSTIN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form gstin vs gst_certificate gstin
- GST_NAME: UNABLE_TO_VERIFY ? Form legal_name vs gst_certificate legal_name
- ENTITY: UNABLE_TO_VERIFY ? Form entity_type vs gst_certificate constitution_of_business
- ADDRESS: UNABLE_TO_VERIFY ? Form registered_address vs gst_certificate registered_address
- PAN_NAME: UNABLE_TO_VERIFY ? Form legal_name vs pan_document legal_name
- INCORPORATION: UNABLE_TO_VERIFY ? Form date_of_incorporation vs pan_document date_of_incorporation
- BANK_HOLDER: UNABLE_TO_VERIFY ? Form legal_name vs bank_verification account_holder_name
- ACCOUNT_HOLDER_NAME_MATCH: UNABLE_TO_VERIFY ? Form account_holder_name vs bank_verification account_holder_name
- ACCOUNT_NUMBER_MATCH: UNABLE_TO_VERIFY ? Form account_number vs bank_verification account_number
- BRANCH_NAME_MATCH: UNABLE_TO_VERIFY ? Form branch_name vs bank_verification branch_name
- IFSC_MATCH: UNABLE_TO_VERIFY ? Form ifsc vs bank_verification ifsc
- ACCOUNT_TYPE_MATCH: UNABLE_TO_VERIFY ? Form account_type vs bank_verification account_type
- GSTIN_FORM_PAN: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs form
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- CROSS_GST_PAN_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs PAN legal name
- CROSS_GST_BANK_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs bank holder
- DUPLICATE_GSTIN: UNABLE_TO_VERIFY ? No separate approved registration with the same GSTIN
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PAN_MULTIPLE_GSTIN: UNABLE_TO_VERIFY ? PAN and GSTIN required for registration relationship check
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: VENDOR / REPLACE_DOCUMENT; documents=['gst_certificate'], fields=['pan', 'date_of_incorporation'], reupload=True
- pan_document: SYSTEM / RETRY_PROCESSING; documents=['pan_document'], fields=[], reupload=False
- bank_verification: SYSTEM / RETRY_PROCESSING; documents=['bank_verification'], fields=[], reupload=False

Action assessment: Expected approval/no corrective action, but evidence is unresolved; the resulting review/replacement is a false non-approval against the dataset. It may be internally consistent with the accepted evidence, not proof that the source vendor is deficient.

### H03: actual PENDING, expected APPROVED
Budget-limited: True

- **H03-GST** ? llm-assisted; no technical failure classification; complete=True; missing annotated fields: none; incorrect non-null fields: none; ambiguity: none.
- **H03-PAN** ? deterministic; TRANSIENT; complete=False; missing annotated fields: pan, legal_name, date_of_incorporation; incorrect non-null fields: none; ambiguity: {'pan': 'invalid source value', 'legal_name': 'missing', 'date_of_incorporation': 'invalid source value'}.
  - Runtime explanation: pan: invalid source value; legal_name: missing; date_of_incorporation: invalid source value; provider timeout or connection failure
  - Rejected claim: {'field': 'pan', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
  - Rejected claim: {'field': 'legal_name', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
  - Rejected claim: {'field': 'date_of_incorporation', 'stage': 'source_evidence_validation', 'reason': 'QUOTE_NOT_ON_SOURCE_PAGE'}
- **H03-BANK** ? llm-assisted; TRANSIENT; complete=False; missing annotated fields: account_holder_name, micr, certification_date; incorrect non-null fields: branch_name; ambiguity: {'account_holder_name': 'missing'}.
  - Runtime explanation: account_holder_name: missing; provider timeout or connection failure
  - Rejected claim: {'field': 'account_holder_name', 'stage': 'source_evidence_validation', 'reason': 'UNSUPPORTED_ROLE_OR_INJECTION_CONTEXT'}

Actual non-pass business rules:
- FORM: FAIL ? Missing: account_holder_name, date_of_incorporation
- pan_document: FAIL ? pan: invalid source value; legal_name: missing; date_of_incorporation: invalid source value; provider timeout or connection failure
- bank_verification: FAIL ? account_holder_name: missing; provider timeout or connection failure
- date_of_incorporation: UNABLE_TO_VERIFY ? date_of_incorporation (ISO date and chronology)
- valid_from: UNABLE_TO_VERIFY ? valid_from (ISO date and chronology)
- issue_date: UNABLE_TO_VERIFY ? issue_date (ISO date and chronology)
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- PAN_NAME: UNABLE_TO_VERIFY ? Form legal_name vs pan_document legal_name
- INCORPORATION: UNABLE_TO_VERIFY ? Form date_of_incorporation vs pan_document date_of_incorporation
- BANK_HOLDER: UNABLE_TO_VERIFY ? Form legal_name vs bank_verification account_holder_name
- ACCOUNT_HOLDER_NAME_MATCH: UNABLE_TO_VERIFY ? Form account_holder_name vs bank_verification account_holder_name
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- CROSS_GST_PAN_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs PAN legal name
- CROSS_GST_BANK_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs bank holder
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- pan_document: SYSTEM / RETRY_PROCESSING; documents=['pan_document'], fields=[], reupload=False
- bank_verification: SYSTEM / RETRY_PROCESSING; documents=['bank_verification'], fields=[], reupload=False

Action assessment: Expected approval/no corrective action, but evidence is unresolved; the resulting review/replacement is a false non-approval against the dataset. It may be internally consistent with the accepted evidence, not proof that the source vendor is deficient.

### H04: actual PENDING, expected APPROVED
Budget-limited: True

- **H04-GST** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: gstin; incorrect non-null fields: none; ambiguity: {'gstin': 'invalid source value'}.
  - Runtime explanation: gstin: invalid source value
- **H04-PAN** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: pan; incorrect non-null fields: none; ambiguity: {'pan': 'invalid source value'}.
  - Runtime explanation: pan: invalid source value
- **H04-BANK** ? deterministic; TRANSIENT; complete=False; missing annotated fields: account_holder_name, certification_date; incorrect non-null fields: branch_name; ambiguity: {'account_holder_name': 'missing', 'certification_date': 'invalid source value'}.
  - Runtime explanation: account_holder_name: missing; certification_date: invalid source value; provider timeout or connection failure

Actual non-pass business rules:
- FORM: FAIL ? Missing: account_holder_name, gstin, pan
- gst_certificate: FAIL ? gstin: invalid source value
- pan_document: FAIL ? pan: invalid source value
- bank_verification: FAIL ? account_holder_name: missing; certification_date: invalid source value; provider timeout or connection failure
- pan: UNABLE_TO_VERIFY ? pan: [A-Z]{3}C[A-Z][0-9]{4}[A-Z]
- GSTIN: UNABLE_TO_VERIFY ? GSTIN summary; detailed jurisdiction/structure/checksum/corporate-PAN checks recorded separately
- GSTIN_STRUCTURE: UNABLE_TO_VERIFY ? GSTIN must have the 15-character registration structure, entity sequence and Z marker.
- GSTIN_JURISDICTION: UNABLE_TO_VERIFY ? GSTIN jurisdiction must be in the documented current Indian GST jurisdiction reference (not foreign/historical/unknown codes).
- GSTIN_CHECKSUM: UNABLE_TO_VERIFY ? GSTIN base-36 check digit must match the preceding fourteen characters.
- GSTIN_EMBEDDED_PAN: UNABLE_TO_VERIFY ? GSTIN embedded PAN must have the corporate-PAN structure with fourth letter C; identity consistency is checked separately.
- GSTIN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form gstin vs gst_certificate gstin
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- BANK_HOLDER: UNABLE_TO_VERIFY ? Form legal_name vs bank_verification account_holder_name
- ACCOUNT_HOLDER_NAME_MATCH: UNABLE_TO_VERIFY ? Form account_holder_name vs bank_verification account_holder_name
- GSTIN_FORM_PAN: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs form
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- CROSS_GST_BANK_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs bank holder
- DUPLICATE_GSTIN: UNABLE_TO_VERIFY ? No separate approved registration with the same GSTIN
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PAN_MULTIPLE_GSTIN: UNABLE_TO_VERIFY ? PAN and GSTIN required for registration relationship check
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['gst_certificate'], fields=['gstin'], reupload=False
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['pan'], reupload=False
- bank_verification: SYSTEM / RETRY_PROCESSING; documents=['bank_verification'], fields=[], reupload=False

Action assessment: Expected approval/no corrective action, but evidence is unresolved; the resulting review/replacement is a false non-approval against the dataset. It may be internally consistent with the accepted evidence, not proof that the source vendor is deficient.

### H05: actual PENDING, expected PENDING
Budget-limited: False

- **H05-GST** ? deterministic; CONFLICT; complete=False; missing annotated fields: legal_name, trade_name, valid_from, issue_date; incorrect non-null fields: none; ambiguity: {'legal_name': 'conflicting candidates', 'valid_from': 'missing', 'issue_date': 'missing'}.
  - Runtime explanation: legal_name: conflicting candidates; valid_from: missing; issue_date: missing
- **H05-PAN** ? deterministic; UNCERTAIN; complete=False; missing annotated fields: pan; incorrect non-null fields: none; ambiguity: {'pan': 'invalid source value'}.
  - Runtime explanation: pan: invalid source value
- **H05-BANK** ? deterministic; CONFLICT; complete=False; missing annotated fields: branch_name, certification_date; incorrect non-null fields: none; ambiguity: {'branch_name': 'conflicting candidates', 'certification_date': 'invalid source value', 'account_number': 'conflicting candidates'}.
  - Runtime explanation: branch_name: conflicting candidates; certification_date: invalid source value; account_number: conflicting candidates

Actual non-pass business rules:
- FORM: FAIL ? Missing: account_number, branch_name, legal_name
- gst_certificate: FAIL ? legal_name: conflicting candidates; valid_from: missing; issue_date: missing
- pan_document: FAIL ? pan: invalid source value
- bank_verification: FAIL ? branch_name: conflicting candidates; certification_date: invalid source value; account_number: conflicting candidates
- account_number: UNABLE_TO_VERIFY ? account_number: [0-9]{8,18}
- valid_from: UNABLE_TO_VERIFY ? valid_from (ISO date and chronology)
- issue_date: UNABLE_TO_VERIFY ? issue_date (ISO date and chronology)
- GST_NAME: UNABLE_TO_VERIFY ? Form legal_name vs gst_certificate legal_name
- PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Form pan vs pan_document pan
- PAN_NAME: UNABLE_TO_VERIFY ? Form legal_name vs pan_document legal_name
- BANK_HOLDER: UNABLE_TO_VERIFY ? Form legal_name vs bank_verification account_holder_name
- ACCOUNT_NUMBER_MATCH: UNABLE_TO_VERIFY ? Form account_number vs bank_verification account_number
- BRANCH_NAME_MATCH: UNABLE_TO_VERIFY ? Form branch_name vs bank_verification branch_name
- GSTIN_PAN_DOCUMENT_MISMATCH: UNABLE_TO_VERIFY ? Embedded PAN in both GSTINs vs PAN document
- CROSS_GST_PAN_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs PAN legal name
- CROSS_GST_BANK_NAME: UNABLE_TO_VERIFY ? Independent GST legal name vs bank holder
- SHARED_BANK_ACCOUNT: UNABLE_TO_VERIFY ? No shared banking conflict
- PROHIBITED_IDENTITY: UNABLE_TO_VERIFY ? Identity evidence is insufficient for policy screening

Actual issue/action routing:
- gst_certificate: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['gst_certificate'], fields=['legal_name', 'valid_from', 'issue_date'], reupload=False
- pan_document: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['pan_document'], fields=['pan'], reupload=False
- bank_verification: PROCUREMENT_REVIEWER / AWAIT_HUMAN_REVIEW; documents=['bank_verification'], fields=['branch_name', 'certification_date', 'account_number'], reupload=False

Action assessment: Expected account-number review is correctly routed to a procurement reviewer, with the bank document and account_number field identified and no automatic reupload. Actual bank contact or resolution was not performed. Additional false conflicts remain visible in the document list.

## Three largest blocking document families among false non-approvals (cold run)

Counts are overlapping vendor coverage, not disjoint causal shares:

1. **PAN evidence not complete: 4/4 expected-approval vendors.** Invalid deterministic source candidates, missing fields and rejected semantic quotations prevent verified corporate PAN/incorporation evidence.
2. **Bank evidence not complete: 4/4 expected-approval vendors.** Role/quotation validation failures, false branch ambiguity, malformed optional values and date parsing prevent a complete bank document. H03 branch naming additionally differs from the annotation by the word Branch; that is a normalization/representation mismatch, not demonstrated fabrication.
3. **GST evidence/type failure: 3/4 expected-approval vendors.** H01 GSTIN evidence lacks accepted semantic role context; H02 is classified as the wrong upload type; H04 retains an invalid GSTIN candidate. H03 GST is the one successful complete cold document.

These observations identify limitations of the frozen system. No parser, prompt, alias, validator or policy was changed during the evaluation.
