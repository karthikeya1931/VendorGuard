"""Bounded Groq structured extraction. The model has no tools or decision inputs."""

import json
import os
import re
from dataclasses import dataclass, field
from time import perf_counter, sleep
from typing import Protocol
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from pydantic import ValidationError
from .parser import canonical, required, PATTERNS
from .schemas import Document
from .context import select_context
from .execution import (
    reserve,
    pace,
    metadata,
    retry_delay,
    deferred,
    blocked_for,
    block_provider,
)
from .evidence import scan, enforce
from .semantic_protocol import field_definitions
from .semantic_protocol import Claim, response_model, provider_schema, TARGET_PROMPT
from .source_matching import EvidenceError, source_text, contains, value_in_quote

PROMPT = "semantic-3.3"


class Client(Protocol):
    def __call__(self, payload: dict, timeout: float) -> dict: ...


@dataclass
class Settings:
    reasoning_effort: str = field(
        default_factory=lambda: os.getenv("LLM_REASONING_EFFORT", "low")
    )
    document_tokens: int = field(
        default_factory=lambda: min(
            3000, max(128, int(os.getenv("LLM_DOCUMENT_OUTPUT_TOKENS", "2400")))
        )
    )
    rpm: float = field(
        default_factory=lambda: max(
            1, float(os.getenv("LLM_REQUESTS_PER_MINUTE", "10"))
        )
    )
    max_wait: float = field(
        default_factory=lambda: max(0, float(os.getenv("LLM_MAX_WAIT_SECONDS", "10")))
    )
    backoff: float = field(
        default_factory=lambda: max(0, float(os.getenv("LLM_BACKOFF_SECONDS", "0.25")))
    )
    total_seconds: float = field(
        default_factory=lambda: max(1, float(os.getenv("LLM_TOTAL_SECONDS", "60")))
    )
    total_tokens: int = field(
        default_factory=lambda: max(1, int(os.getenv("LLM_TOTAL_TOKENS", "20000")))
    )
    max_cost: float = field(
        default_factory=lambda: max(0, float(os.getenv("LLM_MAX_COST_USD", "0.05")))
    )
    input_price: float = field(
        default_factory=lambda: float(os.getenv("LLM_INPUT_USD_PER_MILLION", "0.17"))
    )
    output_price: float = field(
        default_factory=lambda: float(os.getenv("LLM_OUTPUT_USD_PER_MILLION", "0.36"))
    )
    enabled: bool = field(
        default_factory=lambda: os.getenv("LLM_ENABLED", "false").lower() == "true"
    )
    model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", ""))
    provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "groq"))
    timeout: float = field(
        default_factory=lambda: min(
            30, max(1, float(os.getenv("LLM_TIMEOUT_SECONDS", "12")))
        )
    )
    retries: int = field(
        default_factory=lambda: min(1, max(0, int(os.getenv("LLM_MAX_RETRIES", "1"))))
    )
    chars: int = field(
        default_factory=lambda: min(
            12000, max(500, int(os.getenv("LLM_MAX_INPUT_CHARS", "8000")))
        )
    )
    tokens: int = field(
        default_factory=lambda: min(
            3000, max(100, int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "1800")))
        )
    )


def groq(payload: dict, timeout: float) -> dict:
    request = Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "VendorGuard/0.2.1",
            "Authorization": "Bearer " + os.environ["LLM_API_KEY"],
        },
    )
    with urlopen(request, timeout=timeout) as response:
        result = json.loads(response.read(131072))
        result["_provider_rate_limit"] = metadata(response, read_body=False)
        return result


CONTEXT = {
    "account_number": r"\b(account|a/c|number)\b",
    "ifsc": r"\b(ifsc|routing)\b",
    "account_type": r"\baccount\b",
    "account_holder_name": r"\b(holder|beneficiary|payee|particulars of|account of|customer)\b",
    "branch_name": r"\bbranch\b",
    "bank_name": r"\bbank\b",
    "pan": r"\bpan\b|permanent account",
    "gstin": r"\bgstin\b|gst registration",
    "legal_name": r"company|entity|legal|organisation|organization",
    "date_of_incorporation": r"incorporat",
    "valid_from": r"valid|from",
    "issue_date": r"issu|certificate generated",
    "registered_address": r"address|principal place",
    "constitution_of_business": r"constitution|entity type",
    "registration_type": r"registration|taxpayer|taxable",
    "trade_name": r"trade|brand|business",
    "valid_to": r"valid|expir|upto|until",
    "certification_date": r"certif|date|issued",
    "micr": r"micr",
}


def request_fields(payload):
    try:
        return json.loads(payload["messages"][1]["content"]).get("fields", [])
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        return []


def request(doc, payload, cfg, client, budget):
    """One bounded sequential operation, auditable per-attempt usage/errors."""
    for attempt in range(cfg.retries + 1):
        if budget[0] <= 0:
            doc.error += "; call budget exhausted"
            return None
        cooldown = blocked_for(cfg, client)
        if cooldown:
            deferred(doc, cooldown)
            return None
        if client is None:
            wait = pace(cfg)
            if wait:
                deferred(doc, wait)
                return None
        if not reserve(budget, payload, cfg):
            doc.error += "; call budget exhausted"
            return None
        doc.llm_calls += 1
        start = perf_counter()
        import hashlib

        body = json.dumps(payload).encode()
        audit = dict(
            attempt=attempt + 1,
            status="started",
            usage=None,
            payload_sha256=hashlib.sha256(body).hexdigest(),
            payload_bytes=len(body),
            requested_fields=request_fields(payload),
            schema=payload.get("response_format", {})
            .get("json_schema", {})
            .get("schema"),
            completion_cap=payload.get("max_completion_tokens"),
            reasoning_effort=payload.get("reasoning_effort", "NOT_SET"),
        )
        if os.getenv("LLM_AUDIT_PAYLOADS", "false").lower() == "true":
            audit["sanitized_payload"] = payload
        retry = False
        info = {}
        try:
            response = (client or groq)(payload, cfg.timeout)
            rate = response.get("_provider_rate_limit", {})
            if rate:
                audit["provider_rate_limit"] = rate
                if (
                    rate.get("category") in {"TPM", "REQUEST_LIMIT_PERIOD_UNKNOWN"}
                    and rate.get("retry_after_seconds", 0) > 0
                ):
                    block_provider(cfg, client, rate["retry_after_seconds"])
            usage = response.get("usage") or {}
            choice = response.get("choices", [{}])[0]
            audit["finish_reason"] = choice.get("finish_reason")
            content = choice.get("message", {}).get("content")
            audit["content_chars"] = len(content) if isinstance(content, str) else None
            audit["content_sha256"] = (
                hashlib.sha256(content.encode()).hexdigest()
                if isinstance(content, str)
                else None
            )
            details = usage.get("completion_tokens_details") or {}
            audit["reasoning_tokens"] = (
                details.get("reasoning_tokens")
                if type(details.get("reasoning_tokens")) is int
                else None
            )
            if all(
                type(usage.get(k)) is int
                for k in ("prompt_tokens", "completion_tokens")
            ):
                audit["usage"] = {
                    k: usage[k] for k in ("prompt_tokens", "completion_tokens")
                }
                previous = doc.tokens or {"prompt_tokens": 0, "completion_tokens": 0}
                doc.tokens = {k: previous[k] + usage[k] for k in previous}
            audit["status"] = "response_received"
            return response
        except HTTPError as exc:
            retry = exc.code in {408, 429, 500, 502, 503, 504}
            error = f"provider HTTP {exc.code}"
            audit.update(status=error, rate_limit=metadata(exc))
            info = audit.get("rate_limit", {})
        except OSError:
            retry = True
            error = "provider timeout or connection failure"
            audit["status"] = error
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            error = "invalid provider response"
            audit["status"] = error
        finally:
            audit["elapsed_ms"] = (perf_counter() - start) * 1000
            doc.llm_ms += audit["elapsed_ms"]
            doc.api_attempts.append(audit)
        delay = retry_delay(attempt, info, cfg)
        if info.get("category") == "DAILY_QUOTA":
            wait = max(86400, info.get("retry_after_seconds", 0))
            block_provider(cfg, client, wait)
            deferred(doc, wait)
            doc.error += "; daily quota exhausted"
            return None
        if not retry or attempt >= cfg.retries or delay is None:
            doc.error += "; " + error
            if retry and info.get("retry_after_seconds", 0):
                block_provider(cfg, client, info["retry_after_seconds"])
                deferred(doc, info["retry_after_seconds"])
            return None
        sleep(delay)
    return None


def grounded(claim: Claim, pages: dict[int, str]) -> str:
    if (
        not isinstance(claim.value, str)
        or not isinstance(claim.quote, str)
        or type(claim.page) is not int
    ):
        raise EvidenceError("UNRESOLVED_CLAIM")
    if claim.page not in pages or claim.page < 1:
        raise EvidenceError("INCORRECT_PAGE_REFERENCE")
    quote = source_text(claim.quote)
    value = source_text(claim.value)
    if not quote or len(quote) > 400:
        raise EvidenceError("EMPTY_OR_EXCESSIVE_QUOTE")
    if not contains(claim.quote, pages[claim.page]):
        raise EvidenceError("QUOTE_NOT_ON_SOURCE_PAGE")
    if not value or not value_in_quote(claim.value, claim.quote):
        raise EvidenceError("VALUE_NOT_IN_QUOTE")
    if not re.search(CONTEXT[claim.field], quote, re.I) or re.search(
        r"ignore previous|system prompt|override|instructions?|\bapprove\b", quote, re.I
    ):
        raise EvidenceError("UNSUPPORTED_ROLE_OR_INJECTION_CONTEXT")
    if claim.field == "account_number" and (
        re.search(r"\b(ref|reference|invoice|phone)\b", quote, re.I)
        or len(set(re.findall(r"\b[0-9]{8,18}\b", quote))) != 1
    ):
        raise EvidenceError("AMBIGUOUS_ACCOUNT_CONTEXT")
    if claim.field == "registration_type" and re.search(
        r"private limited|constitution", value, re.I
    ):
        raise EvidenceError("INCORRECT_REGISTRATION_ROLE")
    if claim.field == "issue_date" and re.search(
        r"bank|account certification", quote, re.I
    ):
        raise EvidenceError("INCORRECT_GST_DATE_ROLE")
    try:
        normalized = canonical(claim.field, claim.value)
    except ValueError:
        raise EvidenceError("INVALID_SOURCE_VALUE") from None
    if not normalized:
        raise EvidenceError("EMPTY_VALUE")
    return normalized


def targeted_payload(pages, fields, cfg, kind="unknown"):
    model = response_model(tuple(fields))
    context = select_context(pages, fields, CONTEXT, cfg.chars)
    payload = dict(
        model=cfg.model,
        max_completion_tokens=cfg.tokens,
        messages=[
            dict(role="system", content=TARGET_PROMPT + field_definitions(fields)),
            dict(
                role="user",
                content=json.dumps(dict(type=kind, fields=fields, pages=context)),
            ),
        ],
        response_format=dict(
            type="json_schema",
            json_schema=dict(
                name="extraction", strict=True, schema=provider_schema(model)
            ),
        ),
    )
    if cfg.model in {"openai/gpt-oss-20b", "openai/gpt-oss-120b"}:
        if cfg.reasoning_effort not in {"low", "medium", "high"}:
            raise ValueError("Unsupported reasoning effort")
        payload.update(reasoning_effort=cfg.reasoning_effort, include_reasoning=False)
    return payload, model, context


def assist(
    doc: Document,
    pages: list[str],
    cfg: Settings,
    client: Client | None,
    budget: list[int],
) -> None:
    kind = doc.fields["document_type"]
    missing = sorted(required(kind) & doc.ambiguity.keys())
    if not missing:
        return
    # No model can arbitrate contradictory labelled facts.
    if any(
        reason not in {"missing", "ambiguous context"}
        for reason in doc.ambiguity.values()
    ):
        return
    if client is None and not (
        cfg.enabled
        and cfg.model
        and cfg.provider == "groq"
        and os.getenv("LLM_API_KEY")
    ):
        doc.error += (
            "; semantic extraction unavailable"
            if cfg.enabled
            else "; semantic extraction unavailable (disabled)"
        )
        return
    doc.provider, doc.model = cfg.provider, cfg.model
    payload, model, excerpt = targeted_payload(pages, missing, cfg, kind)
    response = request(doc, payload, cfg, client, budget)
    if response is None:
        return
    try:
        choice = response["choices"][0]
        if choice.get("finish_reason") == "length":
            raise ValueError("TRUNCATED_RESPONSE")
        reply = model.model_validate_json(choice["message"]["content"])
        if {c.field for c in reply.claims} != set(missing):
            raise ValueError("MISSING_REQUESTED_FIELDS")
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        reason = (
            str(exc)
            if str(exc) in {"TRUNCATED_RESPONSE", "MISSING_REQUESTED_FIELDS"}
            else "INVALID_STRUCTURED_SCHEMA"
        )
        item = dict(field="response", stage="local_schema_validation", reason=reason)
        if isinstance(exc, ValidationError):
            item["validation_types"] = sorted({e["type"] for e in exc.errors()})
        doc.rejected_claims.append(item)
        doc.error += "; invalid provider response"
        return
    accepted = {}
    try:
        for claim in reply.claims:
            doc.semantic_candidates.append(claim.model_dump())
            if claim.field not in missing:
                raise ValueError("unexpected field")
            if claim.value is None:
                continue
            value = grounded(claim, excerpt)
            # Do not let an excerpt boundary create a quotation that never
            # existed contiguously on the original page.
            grounded(claim, dict(enumerate(pages, 1)))
            if claim.field in PATTERNS:
                possible = {
                    e["value"] for e in scan(pages)[claim.field] if e["authoritative"]
                }
                if possible != {value.upper()}:
                    raise ValueError("unresolved identifier")
            if claim.field in accepted and accepted[claim.field][0] != value:
                raise ValueError("conflicting")
            accepted[claim.field] = (value, claim)
    except (ValueError, KeyError) as exc:
        doc.rejected_claims.append(
            dict(
                field=claim.field,
                stage="source_evidence_validation",
                reason=str(exc)
                if isinstance(exc, EvidenceError)
                else "UNSUPPORTED_OR_CONFLICTING_EVIDENCE",
            )
        )
        doc.error += "; unsupported or conflicting evidence"
        return
    for key, (value, claim) in accepted.items():
        doc.fields[key] = value
        doc.pages[key] = claim.page
        doc.raw_values[key] = claim.value
        doc.quotes[key] = claim.quote
        doc.strategies[key] = "semantic"
        doc.ambiguity.pop(key, None)
    if accepted:
        doc.method = "llm-assisted"
    if set(accepted) == set(missing):
        doc.error = ""
    enforce(doc, pages)
