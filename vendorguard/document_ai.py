"""Separate source-grounded classification and document-specific extraction."""

import json
import os
from pydantic import ValidationError
from .semantic_protocol import DocumentReply as DocumentReply
from .semantic_protocol import (
    response_model,
    provider_schema,
    TARGET_PROMPT,
    field_definitions,
    ClassificationReply,
    CLASSIFY_PROMPT,
)
from .source_matching import EvidenceError
from .parser import TYPES, KEYS, required
from .semantic import CONTEXT, grounded, request
from .evidence import classification_grounded, enforce, scan
from .context import select_context

KINDS = dict(zip(("GST", "PAN", "BANK"), TYPES))


def interpret(doc, pages, cfg, client, budget):
    if not pages:
        return
    if client is None and not (
        cfg.enabled
        and cfg.provider == "groq"
        and cfg.model
        and os.getenv("LLM_API_KEY")
    ):
        doc.error += (
            "; semantic extraction unavailable"
            if cfg.enabled
            else "; semantic extraction unavailable (disabled)"
        )
        return
    known = doc.fields.get("document_type")
    if not known:
        if not classify(doc, pages, cfg, client, budget):
            return
        known = doc.fields["document_type"]
    blocked = {
        k
        for k, v in doc.ambiguity.items()
        if v in {"conflicting candidates", "explicitly absent"}
    }
    requested = sorted(
        (
            (required(known) | set(doc.ambiguity))
            if known
            else set().union(*KEYS.values())
        )
        - {k for k, v in doc.fields.items() if v is not None}
        - blocked
    )
    if not requested and known:
        return
    context = select_context(pages, requested, CONTEXT, cfg.chars)
    model = response_model(tuple(requested))
    payload = dict(
        model=cfg.model,
        max_completion_tokens=cfg.document_tokens,
        messages=[
            dict(role="system", content=TARGET_PROMPT + field_definitions(requested)),
            dict(
                role="user",
                content=json.dumps(
                    dict(type=known or "unknown", fields=requested, pages=context)
                ),
            ),
        ],
        response_format=dict(
            type="json_schema",
            json_schema=dict(
                name="document_extraction",
                strict=True,
                schema=provider_schema(model),
            ),
        ),
    )
    if cfg.model in {"openai/gpt-oss-20b", "openai/gpt-oss-120b"}:
        if cfg.reasoning_effort not in {"low", "medium", "high"}:
            raise ValueError("Unsupported reasoning effort")
        payload.update(reasoning_effort=cfg.reasoning_effort, include_reasoning=False)
    doc.provider, doc.model = cfg.provider, cfg.model
    response = request(doc, payload, cfg, client, budget)
    if response is None:
        return
    try:
        choice = response["choices"][0]
        if choice.get("finish_reason") == "length":
            raise EvidenceError("TRUNCATED_RESPONSE")
        reply = model.model_validate_json(choice["message"]["content"])
        doc.semantic_candidates.extend(
            dict(source="document", **c.model_dump()) for c in reply.claims
        )
        detected = known
        relevant = set(requested) & set(KEYS[detected])
        if {c.field for c in reply.claims} != relevant:
            raise EvidenceError("MISSING_OR_UNEXPECTED_FIELDS")
        scans = scan(pages)
        all_claims = reply.claims
        valid = {}
        for claim in all_claims:
            if claim.value is None:
                continue
            try:
                if claim.field not in relevant:
                    raise ValueError("unrequested field")
                value = grounded(claim, context)
                grounded(claim, dict(enumerate(pages, 1)))
                if claim.field in scans:
                    candidates = {
                        e["value"] for e in scans[claim.field] if e["authoritative"]
                    }
                    if candidates != {value.upper()}:
                        raise ValueError("unresolved identifier roles/conflicts")
                valid.setdefault(claim.field, []).append((value, claim))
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
        for key, entries in valid.items():
            if len({v for v, _ in entries}) != 1:
                doc.ambiguity[key] = "conflicting candidates"
                continue
            value, claim = entries[0]
            doc.fields[key] = value
            (
                doc.raw_values[key],
                doc.quotes[key],
                doc.pages[key],
                doc.strategies[key],
            ) = claim.value, claim.quote, claim.page, "semantic"
            doc.ambiguity.pop(key, None)
        for key in KEYS[detected]:
            doc.fields.setdefault(key, None)
            if key in required(detected) and doc.fields[key] is None:
                doc.ambiguity.setdefault(key, "missing")
        if valid:
            doc.method = "llm-assisted"
        doc.error = "; ".join(f"{k}: {v}" for k, v in doc.ambiguity.items())
        enforce(doc, pages)
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        reason = (
            str(exc) if isinstance(exc, EvidenceError) else "INVALID_STRUCTURED_SCHEMA"
        )
        stage = (
            "classification_validation"
            if reason.startswith(("CLASSIFICATION_", "UNSUPPORTED_CLASSIFICATION"))
            else "local_schema_validation"
        )
        item = dict(field="document", stage=stage, reason=reason)
        if isinstance(exc, ValidationError):
            item["validation_types"] = sorted({e["type"] for e in exc.errors()})
        doc.rejected_claims.append(item)
        doc.error += "; invalid or unsupported document response"


def classify(doc, pages, cfg, client, budget):
    context = select_context(pages, list(CONTEXT), CONTEXT, cfg.chars)
    payload = dict(
        model=cfg.model,
        max_completion_tokens=min(cfg.tokens, 900),
        messages=[
            dict(role="system", content=CLASSIFY_PROMPT),
            dict(
                role="user",
                content=json.dumps(dict(type="unknown", fields=[], pages=context)),
            ),
        ],
        response_format=dict(
            type="json_schema",
            json_schema=dict(
                name="document_classification",
                strict=True,
                schema=provider_schema(ClassificationReply),
            ),
        ),
    )
    if cfg.model.startswith("openai/gpt-oss-"):
        payload.update(reasoning_effort=cfg.reasoning_effort, include_reasoning=False)
    response = request(doc, payload, cfg, client, budget)
    if response is None:
        return False
    try:
        choice = response["choices"][0]
        if choice.get("finish_reason") == "length":
            raise EvidenceError("TRUNCATED_CLASSIFICATION")
        reply = ClassificationReply.model_validate_json(choice["message"]["content"])
        if reply.evidence and not classification_grounded(
            "AMBIGUOUS",
            [e.model_dump() for e in reply.evidence],
            dict(enumerate(pages, 1)),
        ):
            raise EvidenceError("CLASSIFICATION_QUOTE_NOT_ON_PAGE")
        if reply.detected_type in {"UNKNOWN", "AMBIGUOUS"}:
            doc.classification = "AMBIGUOUS"
            doc.error = "Unresolved document classification"
            return False
        evidence = [e.model_dump() for e in reply.evidence]
        if not evidence or not classification_grounded(
            reply.detected_type, evidence, dict(enumerate(pages, 1))
        ):
            raise EvidenceError("UNSUPPORTED_CLASSIFICATION_EVIDENCE")
        doc.classification_evidence.extend(
            dict(source="semantic", detected_type=reply.detected_type, **e)
            for e in evidence
        )
        doc.classification = reply.detected_type
        if reply.detected_type == "OTHER":
            doc.error = "Unsupported document classification"
            return False
        doc.fields["document_type"] = KINDS[reply.detected_type]
        return True
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        doc.rejected_claims.append(
            dict(
                field="document",
                stage="classification_validation",
                reason=str(exc)
                if isinstance(exc, EvidenceError)
                else "INVALID_CLASSIFICATION_SCHEMA",
            )
        )
        doc.error += "; invalid or unsupported classification response"
        return False
