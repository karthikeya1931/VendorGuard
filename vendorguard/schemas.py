from typing import Literal
from pydantic import BaseModel, ConfigDict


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


class Document(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    digest: str = ""
    fields: dict[str, str | None] = {}
    pages: dict[str, int] = {}
    raw_values: dict[str, str] = {}
    quotes: dict[str, str] = {}
    error: str = ""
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


class RuleResult(BaseModel, frozen=True):
    rule_id: str
    stage: str
    result: Literal["PASS", "FAIL", "WARNING", "UNABLE_TO_VERIFY", "NOT_APPLICABLE"]
    severity: Literal["info", "correctable", "high-risk", "blocking"]
    evidence: str
    explanation: str
    required_action: str
    basis: Literal["independent", "same_document_source", "declaration"] = "independent"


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
