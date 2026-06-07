from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError, field_validator

from config.constants import (
    DEFAULT_BACKOFF_MULTIPLIER,
    DEFAULT_LOG_LEVEL,
    DEFAULT_MAX_BACKOFF_SECONDS,
    DEFAULT_MAX_COMPANIES,
    DEFAULT_MAX_PROSPECTS_PER_COMPANY,
    DEFAULT_MAX_RETRIES,
    DEFAULT_OCEAN_FIELDS,
    DEFAULT_PROSPEO_SENIORITIES,
    DEFAULT_REQUEST_TIMEOUT_SECONDS,
)


class Settings(BaseModel):
    app_env: str = "development"
    log_level: str = DEFAULT_LOG_LEVEL
    log_dir: Path = Path("logs")
    data_dir: Path = Path("data") / "runs"

    request_timeout_seconds: int = DEFAULT_REQUEST_TIMEOUT_SECONDS
    max_retries: int = DEFAULT_MAX_RETRIES
    backoff_multiplier: float = DEFAULT_BACKOFF_MULTIPLIER
    max_backoff_seconds: int = DEFAULT_MAX_BACKOFF_SECONDS

    pipeline_max_companies: int = DEFAULT_MAX_COMPANIES
    pipeline_max_prospects_per_company: int = DEFAULT_MAX_PROSPECTS_PER_COMPANY
    pipeline_require_approval: bool = True
    pipeline_auto_approve: bool = False
    pipeline_user_agent: str = "Automated-Outreach-Pipeline/1.0"

    ocean_api_token: str | None = None
    ocean_api_base_url: str = "https://api.ocean.io"
    ocean_warmup_enabled: bool = True
    ocean_page_size: int = 50
    ocean_search_fields: list[str] = Field(default_factory=lambda: list(DEFAULT_OCEAN_FIELDS))
    ocean_search_payload_override: str | None = None

    prospeo_api_key: str | None = None
    prospeo_api_base_url: str = "https://api.prospeo.io"
    prospeo_page_size: int = 25
    prospeo_seniorities: list[str] = Field(default_factory=lambda: list(DEFAULT_PROSPEO_SENIORITIES))
    prospeo_company_batch_size: int = 100

    eazyreach_api_key: str | None = None
    eazyreach_api_base_url: str | None = None
    eazyreach_email_endpoint_path: str | None = None
    eazyreach_auth_header_name: str = "X-API-Key"
    eazyreach_auth_prefix: str = ""
    eazyreach_request_mode: str = "linkedin_url"
    eazyreach_payload_template: str | None = None
    eazyreach_response_email_path: str | None = None
    eazyreach_response_status_path: str | None = None

    brevo_api_key: str | None = None
    brevo_api_base_url: str = "https://api.brevo.com"
    brevo_sender_email: str | None = None
    brevo_sender_name: str | None = None
    brevo_reply_to_email: str | None = None
    brevo_use_sandbox: bool = True
    brevo_template_id: int | None = None

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        return value.upper()

    @field_validator("eazyreach_request_mode")
    @classmethod
    def validate_eazyreach_request_mode(cls, value: str) -> str:
        allowed = {"linkedin_url", "name_company"}
        if value not in allowed:
            raise ValueError(f"eazyreach_request_mode must be one of {sorted(allowed)}")
        return value

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()

        def read_bool(name: str, default: bool) -> bool:
            raw = os.getenv(name)
            if raw is None:
                return default
            return raw.strip().lower() in {"1", "true", "yes", "y", "on"}

        def read_int(name: str, default: int) -> int:
            raw = os.getenv(name)
            return int(raw) if raw is not None else default

        def read_float(name: str, default: float) -> float:
            raw = os.getenv(name)
            return float(raw) if raw is not None else default

        def read_path(name: str, default: Path) -> Path:
            raw = os.getenv(name)
            return Path(raw) if raw is not None else default

        def read_csv(name: str, default: list[str]) -> list[str]:
            raw = os.getenv(name)
            if not raw:
                return list(default)
            return [item.strip() for item in raw.split(",") if item.strip()]

        try:
            return cls(
                app_env=os.getenv("APP_ENV", "development"),
                log_level=os.getenv("LOG_LEVEL", DEFAULT_LOG_LEVEL),
                log_dir=read_path("LOG_DIR", Path("logs")),
                data_dir=read_path("DATA_DIR", Path("data") / "runs"),
                request_timeout_seconds=read_int(
                    "REQUEST_TIMEOUT_SECONDS",
                    DEFAULT_REQUEST_TIMEOUT_SECONDS,
                ),
                max_retries=read_int("MAX_RETRIES", DEFAULT_MAX_RETRIES),
                backoff_multiplier=read_float(
                    "BACKOFF_MULTIPLIER",
                    DEFAULT_BACKOFF_MULTIPLIER,
                ),
                max_backoff_seconds=read_int(
                    "MAX_BACKOFF_SECONDS",
                    DEFAULT_MAX_BACKOFF_SECONDS,
                ),
                pipeline_max_companies=read_int(
                    "PIPELINE_MAX_COMPANIES",
                    DEFAULT_MAX_COMPANIES,
                ),
                pipeline_max_prospects_per_company=read_int(
                    "PIPELINE_MAX_PROSPECTS_PER_COMPANY",
                    DEFAULT_MAX_PROSPECTS_PER_COMPANY,
                ),
                pipeline_require_approval=read_bool("PIPELINE_REQUIRE_APPROVAL", True),
                pipeline_auto_approve=read_bool("PIPELINE_AUTO_APPROVE", False),
                pipeline_user_agent=os.getenv(
                    "HTTP_USER_AGENT",
                    "Automated-Outreach-Pipeline/1.0",
                ),
                ocean_api_token=os.getenv("OCEAN_API_TOKEN"),
                ocean_api_base_url=os.getenv(
                    "OCEAN_API_BASE_URL",
                    "https://api.ocean.io",
                ),
                ocean_warmup_enabled=read_bool("OCEAN_WARMUP_ENABLED", True),
                ocean_page_size=read_int("OCEAN_PAGE_SIZE", 50),
                ocean_search_fields=read_csv("OCEAN_SEARCH_FIELDS", DEFAULT_OCEAN_FIELDS),
                ocean_search_payload_override=os.getenv("OCEAN_SEARCH_PAYLOAD_OVERRIDE"),
                prospeo_api_key=os.getenv("PROSPEO_API_KEY"),
                prospeo_api_base_url=os.getenv(
                    "PROSPEO_API_BASE_URL",
                    "https://api.prospeo.io",
                ),
                prospeo_page_size=read_int("PROSPEO_PAGE_SIZE", 25),
                prospeo_seniorities=read_csv(
                    "PROSPEO_SENIORITIES",
                    DEFAULT_PROSPEO_SENIORITIES,
                ),
                prospeo_company_batch_size=read_int("PROSPEO_COMPANY_BATCH_SIZE", 100),
                eazyreach_api_key=os.getenv("EAZYREACH_API_KEY"),
                eazyreach_api_base_url=os.getenv("EAZYREACH_API_BASE_URL"),
                eazyreach_email_endpoint_path=os.getenv("EAZYREACH_EMAIL_ENDPOINT_PATH"),
                eazyreach_auth_header_name=os.getenv(
                    "EAZYREACH_AUTH_HEADER_NAME",
                    "X-API-Key",
                ),
                eazyreach_auth_prefix=os.getenv("EAZYREACH_AUTH_PREFIX", ""),
                eazyreach_request_mode=os.getenv(
                    "EAZYREACH_REQUEST_MODE",
                    "linkedin_url",
                ),
                eazyreach_payload_template=os.getenv("EAZYREACH_PAYLOAD_TEMPLATE"),
                eazyreach_response_email_path=os.getenv("EAZYREACH_RESPONSE_EMAIL_PATH"),
                eazyreach_response_status_path=os.getenv("EAZYREACH_RESPONSE_STATUS_PATH"),
                brevo_api_key=os.getenv("BREVO_API_KEY"),
                brevo_api_base_url=os.getenv(
                    "BREVO_API_BASE_URL",
                    "https://api.brevo.com",
                ),
                brevo_sender_email=os.getenv("BREVO_SENDER_EMAIL"),
                brevo_sender_name=os.getenv("BREVO_SENDER_NAME"),
                brevo_reply_to_email=os.getenv("BREVO_REPLY_TO_EMAIL"),
                brevo_use_sandbox=read_bool("BREVO_USE_SANDBOX", True),
                brevo_template_id=(
                    int(os.getenv("BREVO_TEMPLATE_ID"))
                    if os.getenv("BREVO_TEMPLATE_ID")
                    else None
                ),
            )
        except ValidationError:
            raise
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid environment configuration: {exc}") from exc

    def parse_ocean_override_payload(self, seed_domain: str) -> dict[str, Any] | None:
        if not self.ocean_search_payload_override:
            return None

        template = self.ocean_search_payload_override.replace("{seed_domain}", seed_domain)
        return json.loads(template)
