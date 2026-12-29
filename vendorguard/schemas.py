from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from uuid import uuid4


class Issue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    issue_id: str = Field(default_factory=lambda: uuid4().hex)
    rule_code: str
    severity: str = "MEDIUM"
    blocking: bool = True
    resolution_owner: Literal[
        "VENDOR", "PROCUREMENT_REVIEWER", "SYSTEM", "SYSTEM_ADMINISTRATOR", "NONE"
    ]
    action_type: Literal[
        "UPLOAD_MISSING_DOCUMENT",
        "REPLACE_DOCUMENT",
        "EDIT_CONTACT_DETAILS",
        "CONFIRM_EXTRACTED_DETAILS",
        "REQUEST_CLARIFICATION",
        "RETRY_PROCESSING",
        "AWAIT_HUMAN_REVIEW",
        "CONTACT_PROCUREMENT",
        "NONE",
    ]
    affected_documents: list[str] = []
    affected_fields: list[str] = []
    reupload_allowed: bool = False
    retry_allowed: bool = False
    human_review_required: bool = False
    vendor_message: str
    internal_message: str = ""
    resolution_status: Literal["OPEN", "WAITING_VENDOR", "RESOLVED"] = "OPEN"


class Form(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_max_length=500)
    legal_name: str = ""
    trade_name: str | None = None
    entity_type: str = ""
    registered_address: str = ""
    date_of_incorporation: str = ""
    product_category: str = ""
    pan: str = ""
    gstin: str = ""
    account_holder_name: str = ""
    bank_name: str = ""
    branch_name: str = ""
    account_number: str = ""
    ifsc: str = ""
    account_type: str = ""
    contact_person: str = ""
    email: str = ""
    phone_number: str | None = None
    correspondence_address: str | None = None
    clarification: str | None = None


class Document(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    digest: str = ""
    fields: dict[str, str | None] = {}
    pages: dict[str, int] = {}
    raw_values: dict[str, str] = {}
    quotes: dict[str, str] = {}
    error: str = ""
    failure_type: str = ""
    method: Literal["deterministic", "failed", "llm-assisted"] = "failed"
    strategies: dict[str, str] = {}
    ambiguity: dict[str, str] = {}
    candidate_counts: dict[str, int] = {}
    cache_hit: bool = False
    preview_reused: bool = False
    llm_calls: int = 0
    llm_ms: float = 0
    tokens: dict[str, int] | None = None
    provider: str = ""
    model: str = ""
    extractor_version: str = ""
    classification: str = "AMBIGUOUS"
    classification_evidence: list[dict] = []
    candidates: dict[str, list[dict]] = {}
    deterministic_candidates: dict[str, list[dict]] = {}
    semantic_candidates: list[dict] = []
    rejected_claims: list[dict] = []
    api_attempts: list[dict] = []
    complete: bool = False
    partial_cache_hit: bool = False
    cache_reason: str = "cold"
    retry_after_seconds: float = 0
    retry_not_before: float = 0


class RuleResult(BaseModel, frozen=True):
    rule_id: str
    stage: str
    result: Literal["PASS", "FAIL", "WARNING", "UNABLE_TO_VERIFY", "NOT_APPLICABLE"]
    severity: Literal["info", "correctable", "high-risk", "blocking"]
    evidence: str
    explanation: str
    required_action: str
    basis: Literal[
        "independent", "same_document_source", "declaration", "reviewer_resolution"
    ] = "independent"

    issues: list[Issue] = []


class Outcome(BaseModel):
    run_id: str
    application_id: str
    status: Literal["APPROVED", "PENDING", "REJECTED"]
    message: str
    rules: list[RuleResult]
    version: int = 1
    review_type: (
        Literal["VENDOR_CORRECTION", "HIGH_RISK_MANUAL_REVIEW", "INTERNAL_REVIEW"]
        | None
    ) = None
    reason_codes: list[str] = []
    vendor_id: str | None = None
    replayed: bool = False

    issues: list[Issue] = []
    resolution_categories: list[str] = []
    technical_status: str = "completed"
