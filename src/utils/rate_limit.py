from __future__ import annotations

from typing import Mapping

from pydantic import BaseModel


class RateLimitState(BaseModel):
    limit: int | None = None
    remaining: int | None = None
    reset_seconds: int | None = None


def extract_rate_limit_state(provider: str, headers: Mapping[str, str]) -> RateLimitState:
    normalized = {key.lower(): value for key, value in headers.items()}

    if provider == "ocean":
        return RateLimitState(
            limit=_int_or_none(normalized.get("x-ratelimit-limit")),
            reset_seconds=_int_or_none(normalized.get("retry-after")),
        )

    if provider == "prospeo":
        return RateLimitState(
            limit=_int_or_none(normalized.get("x-minute-rate-limit")),
            remaining=_int_or_none(normalized.get("x-minute-request-left")),
            reset_seconds=_int_or_none(normalized.get("x-minute-reset-seconds")),
        )

    if provider == "brevo":
        return RateLimitState(
            limit=_int_or_none(normalized.get("x-sib-ratelimit-limit")),
            remaining=_int_or_none(normalized.get("x-sib-ratelimit-remaining")),
            reset_seconds=_int_or_none(normalized.get("x-sib-ratelimit-reset")),
        )

    return RateLimitState(
        limit=_int_or_none(normalized.get("x-ratelimit-limit")),
        remaining=_int_or_none(normalized.get("x-ratelimit-remaining")),
        reset_seconds=_int_or_none(normalized.get("retry-after")),
    )


def _int_or_none(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None
