"""Bounded sequential provider execution and sanitized rate-limit diagnostics."""

from datetime import datetime, UTC
from email.utils import parsedate_to_datetime
import json
import os
import random
import re
from threading import Lock
from time import monotonic, sleep, time


class Budget(list):
    def __init__(self, requests):
        super().__init__([requests])
        self.started = monotonic()
        self.tokens = 0
        self.cost = 0.0


def duration(value):
    if value is None:
        return 0.0
    try:
        return max(0.0, float(value))
    except (ValueError, TypeError):
        pass
    matches = re.findall(r"([0-9]+(?:\.[0-9]+)?)(ms|s|m|h)", str(value))
    if matches:
        return sum(
            float(n) * {"ms": 0.001, "s": 1, "m": 60, "h": 3600}[unit]
            for n, unit in matches
        )
    try:
        return max(0.0, parsedate_to_datetime(str(value)).timestamp() - time())
    except (ValueError, TypeError, OverflowError):
        return 0.0


def metadata(exc, read_body=True):
    headers = {k.lower(): v for k, v in (getattr(exc, "headers", None) or {}).items()}
    safe = {}
    for key in (
        "retry-after",
        "x-ratelimit-limit-requests",
        "x-ratelimit-remaining-requests",
        "x-ratelimit-reset-requests",
        "x-ratelimit-limit-tokens",
        "x-ratelimit-remaining-tokens",
        "x-ratelimit-reset-tokens",
    ):
        value = headers.get(key)
        if (
            value is not None
            and len(str(value)) <= 100
            and (
                re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", str(value))
                or re.fullmatch(r"(?:[0-9]+(?:\.[0-9]+)?(?:ms|s|m|h))+", str(value))
                or (key == "retry-after" and duration(value) > 0)
            )
        ):
            safe[key] = str(value)
    # Inspect only to categorize. Never retain provider prose or error bodies.
    message = ""
    diagnostic = {}
    try:
        raw = exc.read(8192) if read_body else b"{}"
        error = json.loads(raw).get("error", {})
        message = str(error.get("message", "")).lower()
        for key in ("code", "type"):
            value = error.get(key)
            if isinstance(value, str) and re.fullmatch(r"[A-Za-z_]{1,64}", value):
                diagnostic[key] = value
        if (
            diagnostic.get("code") == "json_validate_failed"
            or "failed to generate json" in message
            or "failed to validate json" in message
        ):
            diagnostic["cause"] = "STRUCTURED_OUTPUT_GENERATION_FAILED"
        elif "schema" in message:
            diagnostic["cause"] = "SCHEMA_REJECTED"
        elif "max_completion_tokens" in message or "max tokens" in message:
            diagnostic["cause"] = "OUTPUT_LIMIT"
    except (ValueError, TypeError, AttributeError, OSError):
        pass
    category = "UNKNOWN"
    if re.search(r"daily|per day|\brpd\b|\btpd\b|daily.quota", message):
        category = "DAILY_QUOTA"
    elif re.search(r"tokens per minute|\btpm\b", message):
        category = "TPM"
    elif re.search(r"requests per minute|\brpm\b", message):
        category = "RPM"
    elif safe.get("x-ratelimit-remaining-tokens") == "0":
        category = "TPM"
    elif safe.get("x-ratelimit-remaining-requests") == "0":
        category = "REQUEST_LIMIT_PERIOD_UNKNOWN"
    elif message:
        category = "OTHER_PROVIDER_RESTRICTION"
    wait = max(
        duration(safe.get(k))
        for k in (
            "retry-after",
            "x-ratelimit-reset-requests",
            "x-ratelimit-reset-tokens",
        )
    )
    return dict(
        category=category,
        headers=safe,
        retry_after_seconds=wait,
        provider_error=diagnostic,
    )


def retry_delay(attempt, info, cfg, jitter=random.uniform):
    if info.get("category") == "DAILY_QUOTA":
        return None
    delay = max(
        info.get("retry_after_seconds", 0),
        cfg.backoff * 2**attempt + jitter(0, cfg.backoff),
    )
    return delay if delay <= cfg.max_wait else None


_LOCK = Lock()
_LAST = {}
_BLOCKED = {}


def provider_key(cfg, client):
    return (cfg.provider, cfg.model, client)


def blocked_for(cfg, client):
    with _LOCK:
        return max(0, _BLOCKED.get(provider_key(cfg, client), 0) - time())


def block_provider(cfg, client, seconds):
    with _LOCK:
        _BLOCKED[provider_key(cfg, client)] = time() + seconds


def pace(cfg):
    """Only real provider traffic is paced; injected tests control their own clock."""
    interval = 60 / cfg.rpm if cfg.rpm > 0 else 0
    with _LOCK:
        key = (cfg.provider, cfg.model)
        wait = max(0, _LAST.get(key, 0) + interval - monotonic())
        if wait > cfg.max_wait:
            return wait
        if wait:
            sleep(wait)
        _LAST[key] = monotonic()
    return 0


def reserve(budget, payload, cfg):
    # UTF-8 byte count is a conservative planning proxy, not provider token usage.
    estimate = (
        len(json.dumps(payload).encode("utf-8"))
        + int(payload.get("max_completion_tokens", cfg.tokens))
        + 256
    )
    cost = estimate * max(cfg.input_price, cfg.output_price) / 1_000_000
    if budget[0] <= 0:
        return False
    if isinstance(budget, Budget):
        if (
            monotonic() - budget.started > cfg.total_seconds
            or budget.tokens + estimate > cfg.total_tokens
            or budget.cost + cost > cfg.max_cost
        ):
            return False
        budget.tokens += estimate
        budget.cost += cost
    budget[0] -= 1
    return True


def make_budget():
    return Budget(min(6, max(0, int(os.getenv("LLM_MAX_CALLS", "3")))))


def deferred(doc, seconds):
    doc.retry_after_seconds = float(seconds)
    doc.retry_not_before = time() + float(seconds)
    doc.error += "; provider timeout/rate limit; retry scheduled"
    return datetime.fromtimestamp(doc.retry_not_before, UTC).isoformat()
