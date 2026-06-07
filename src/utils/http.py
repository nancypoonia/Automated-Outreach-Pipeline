from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import requests
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt

from config.settings import Settings
from utils.rate_limit import RateLimitState, extract_rate_limit_state
from utils.retry import HeaderAwareWait


class ProviderApiError(RuntimeError):
    def __init__(
        self,
        provider: str,
        message: str,
        *,
        status_code: int | None = None,
        response_body: Any | None = None,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code
        self.response_body = response_body
        self.retry_after = retry_after


class RetryableApiError(ProviderApiError):
    """Transient provider/API error."""


class AuthenticationError(ProviderApiError):
    """Provider authentication failed."""


class ValidationError(ProviderApiError):
    """Provider rejected the request as invalid."""


class ResponseParsingError(ProviderApiError):
    """Provider returned malformed or unexpected data."""


@dataclass
class HttpResult:
    status_code: int
    headers: dict[str, str]
    json_data: Any | None
    text: str
    latency_ms: int
    rate_limit: RateLimitState


class HttpClient:
    def __init__(self, settings: Settings, logger: logging.Logger) -> None:
        self.settings = settings
        self.logger = logger
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.settings.pipeline_user_agent})

    def request(
        self,
        *,
        provider: str,
        method: str,
        url: str,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        allowed_statuses: tuple[int, ...] = (200, 201),
    ) -> HttpResult:
        correlation_id = str(uuid4())
        combined_headers = dict(headers or {})

        for attempt in Retrying(
            reraise=True,
            stop=stop_after_attempt(self.settings.max_retries),
            wait=HeaderAwareWait(
                self.settings.backoff_multiplier,
                self.settings.max_backoff_seconds,
            ),
            retry=retry_if_exception_type((RetryableApiError, requests.RequestException)),
            before_sleep=self._log_before_sleep(provider, url, correlation_id),
        ):
            with attempt:
                started_at = time.perf_counter()
                response = self.session.request(
                    method=method,
                    url=url,
                    headers=combined_headers,
                    json=json_body,
                    timeout=self.settings.request_timeout_seconds,
                )
                latency_ms = int((time.perf_counter() - started_at) * 1000)
                result = self._build_result(provider, response, latency_ms)
                self._log_response(provider, url, correlation_id, result)
                self._raise_for_status(
                    provider=provider,
                    response=response,
                    result=result,
                    allowed_statuses=allowed_statuses,
                )
                return result

        raise RuntimeError("Retry loop exited unexpectedly.")

    def _build_result(
        self,
        provider: str,
        response: requests.Response,
        latency_ms: int,
    ) -> HttpResult:
        json_data: Any | None = None
        try:
            json_data = response.json()
        except ValueError:
            json_data = None

        return HttpResult(
            status_code=response.status_code,
            headers=dict(response.headers),
            json_data=json_data,
            text=response.text,
            latency_ms=latency_ms,
            rate_limit=extract_rate_limit_state(provider, response.headers),
        )

    def _raise_for_status(
        self,
        *,
        provider: str,
        response: requests.Response,
        result: HttpResult,
        allowed_statuses: tuple[int, ...],
    ) -> None:
        if response.status_code in allowed_statuses:
            return

        detail = self._extract_error_detail(result)
        retry_after = self._extract_retry_after(result.headers)
        message = f"{provider} request failed with status {response.status_code}: {detail}"

        if response.status_code in {401, 403}:
            raise AuthenticationError(
                provider,
                message,
                status_code=response.status_code,
                response_body=result.json_data or result.text,
            )

        if response.status_code == 429 or response.status_code >= 500:
            raise RetryableApiError(
                provider,
                message,
                status_code=response.status_code,
                response_body=result.json_data or result.text,
                retry_after=retry_after,
            )

        if response.status_code in {400, 404, 422}:
            raise ValidationError(
                provider,
                message,
                status_code=response.status_code,
                response_body=result.json_data or result.text,
            )

        raise ProviderApiError(
            provider,
            message,
            status_code=response.status_code,
            response_body=result.json_data or result.text,
        )

    def _extract_error_detail(self, result: HttpResult) -> str:
        if isinstance(result.json_data, dict):
            for key in ("detail", "message", "filter_error", "error_code"):
                value = result.json_data.get(key)
                if value:
                    return str(value)
        if result.text:
            return result.text[:500]
        return "No error detail provided."

    def _extract_retry_after(self, headers: dict[str, str]) -> int | None:
        for key in (
            "Retry-After",
            "retry-after",
            "x-sib-ratelimit-reset",
            "x-minute-reset-seconds",
        ):
            value = headers.get(key)
            if value is None:
                continue
            try:
                return int(float(value))
            except (TypeError, ValueError):
                continue
        return None

    def _log_response(
        self,
        provider: str,
        url: str,
        correlation_id: str,
        result: HttpResult,
    ) -> None:
        self.logger.info(
            "http_response",
            extra={
                "provider": provider,
                "url": url,
                "correlation_id": correlation_id,
                "status_code": result.status_code,
                "latency_ms": result.latency_ms,
                "rate_limit_limit": result.rate_limit.limit,
                "rate_limit_remaining": result.rate_limit.remaining,
                "rate_limit_reset_seconds": result.rate_limit.reset_seconds,
            },
        )

    def _log_before_sleep(self, provider: str, url: str, correlation_id: str):
        def callback(retry_state) -> None:
            exception = retry_state.outcome.exception() if retry_state.outcome else None
            self.logger.warning(
                "http_retry",
                extra={
                    "provider": provider,
                    "url": url,
                    "correlation_id": correlation_id,
                    "attempt_number": retry_state.attempt_number,
                    "sleep_seconds": retry_state.next_action.sleep if retry_state.next_action else None,
                    "error": str(exception) if exception else None,
                },
            )

        return callback
