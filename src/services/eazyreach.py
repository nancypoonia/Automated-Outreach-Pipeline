from __future__ import annotations

import json
import logging
from string import Template
from typing import Any

from config.settings import Settings
from models.email import VerifiedEmailRecord
from models.prospect import ProspectCandidate
from utils.http import HttpClient, ResponseParsingError
from utils.normalization import dot_get


class EazyreachClient:
    def __init__(self, settings: Settings, http_client: HttpClient, logger: logging.Logger) -> None:
        self.settings = settings
        self.http_client = http_client
        self.logger = logger

    @property
    def headers(self) -> dict[str, str]:
        token = f"{self.settings.eazyreach_auth_prefix}{self.settings.eazyreach_api_key or ''}"
        return {
            "Content-Type": "application/json",
            self.settings.eazyreach_auth_header_name: token,
        }

    def resolve_verified_email(self, prospect: ProspectCandidate) -> VerifiedEmailRecord | None:
        if not self.settings.eazyreach_api_base_url or not self.settings.eazyreach_email_endpoint_path:
            raise ResponseParsingError(
                "eazyreach",
                "Eazyreach adapter requires EAZYREACH_API_BASE_URL and EAZYREACH_EMAIL_ENDPOINT_PATH.",
            )

        payload = self._build_payload(prospect)
        result = self.http_client.request(
            provider="eazyreach",
            method="POST",
            url=f"{self.settings.eazyreach_api_base_url.rstrip('/')}/{self.settings.eazyreach_email_endpoint_path.lstrip('/')}",
            headers=self.headers,
            json_body=payload,
        )
        body = result.json_data or {}
        return self._extract_verified_email(body)

    def _build_payload(self, prospect: ProspectCandidate) -> dict[str, Any]:
        if self.settings.eazyreach_payload_template:
            template = Template(self.settings.eazyreach_payload_template)
            rendered = template.safe_substitute(
                linkedin_url=prospect.linkedin_url or "",
                full_name=prospect.full_name,
                first_name=prospect.first_name or "",
                last_name=prospect.last_name or "",
                company_domain=prospect.company_domain,
                company_name=prospect.company_name or "",
            )
            return json.loads(rendered)

        if self.settings.eazyreach_request_mode == "name_company" or not prospect.linkedin_url:
            return {
                "full_name": prospect.full_name,
                "company_domain": prospect.company_domain,
                "company_name": prospect.company_name,
            }

        return {
            "linkedin_url": prospect.linkedin_url,
            "company_domain": prospect.company_domain,
            "full_name": prospect.full_name,
        }

    def _extract_verified_email(self, body: dict[str, Any]) -> VerifiedEmailRecord | None:
        configured_email = (
            dot_get(body, self.settings.eazyreach_response_email_path)
            if self.settings.eazyreach_response_email_path
            else None
        )
        configured_status = (
            dot_get(body, self.settings.eazyreach_response_status_path)
            if self.settings.eazyreach_response_status_path
            else None
        )

        if configured_email:
            if self._status_is_verified(configured_status):
                return VerifiedEmailRecord(
                    email=str(configured_email),
                    status=str(configured_status or "VERIFIED"),
                    raw=body,
                )
            return None

        explicit_verified_email = self._find_key_named(body, "verified_email")
        if explicit_verified_email:
            return VerifiedEmailRecord(
                email=explicit_verified_email,
                status=str(self._find_verification_status(body) or "VERIFIED"),
                raw=body,
            )

        email_candidate = self._find_first_email(body)
        if not email_candidate:
            return None

        status_candidate = self._find_verification_status(body)
        if not self._status_is_verified(status_candidate):
            return None

        return VerifiedEmailRecord(
            email=email_candidate,
            status=str(status_candidate or "VERIFIED"),
            raw=body,
        )

    def _find_key_named(self, value: Any, key_name: str) -> str | None:
        if isinstance(value, dict):
            if key_name in value and isinstance(value[key_name], str) and "@" in value[key_name]:
                return value[key_name]
            for nested in value.values():
                found = self._find_key_named(nested, key_name)
                if found:
                    return found
        elif isinstance(value, list):
            for nested in value:
                found = self._find_key_named(nested, key_name)
                if found:
                    return found
        return None

    def _find_first_email(self, value: Any) -> str | None:
        if isinstance(value, dict):
            for key in ("verified_email", "work_email", "email"):
                candidate = value.get(key)
                if isinstance(candidate, str) and "@" in candidate:
                    return candidate
            for nested in value.values():
                found = self._find_first_email(nested)
                if found:
                    return found
        elif isinstance(value, list):
            for nested in value:
                found = self._find_first_email(nested)
                if found:
                    return found
        return None

    def _find_verification_status(self, value: Any) -> Any:
        if isinstance(value, dict):
            for key in ("status", "email_status", "verification_status", "verified", "is_verified"):
                if key in value:
                    return value[key]
            for nested in value.values():
                found = self._find_verification_status(nested)
                if found is not None:
                    return found
        elif isinstance(value, list):
            for nested in value:
                found = self._find_verification_status(nested)
                if found is not None:
                    return found
        return None

    def _status_is_verified(self, value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if value is None:
            return False
        normalized = str(value).strip().lower()
        return normalized in {"verified", "valid", "deliverable", "success", "ok", "true"}
