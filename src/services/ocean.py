from __future__ import annotations

import logging
from typing import Any

from config.settings import Settings
from models.company import CompanyCandidate
from utils.http import HttpClient, ValidationError
from utils.normalization import compact_whitespace, dot_get


class OceanClient:
    def __init__(self, settings: Settings, http_client: HttpClient, logger: logging.Logger) -> None:
        self.settings = settings
        self.http_client = http_client
        self.logger = logger

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "X-Api-Token": self.settings.ocean_api_token or "",
        }

    def warmup_domain(self, domain: str) -> dict[str, Any]:
        if not self.settings.ocean_warmup_enabled:
            return {"warmup_enabled": False, "domain": domain}

        
        result = self.http_client.request(
            provider="ocean",
            method="POST",
            url=f"{self.settings.ocean_api_base_url}/v2/warmup/companies",
            headers=self.headers,
            json_body={"domains": [domain]},
        )
        return result.json_data or {}

    def find_similar_companies(self, seed_domain: str, limit: int) -> tuple[list[CompanyCandidate], list[dict[str, Any]]]:
        companies: list[CompanyCandidate] = []
        pages: list[dict[str, Any]] = []
        search_after: str | None = None

        while len(companies) < limit:
            payload = self._build_payload(seed_domain=seed_domain, limit=limit, search_after=search_after)
            self.logger.info(f"Ocean payload: {payload}")
            try:
                result = self.http_client.request(
                    provider="ocean",
                    method="POST",
                    url=f"{self.settings.ocean_api_base_url}/v3/search/companies",
                    headers=self.headers,
                    json_body=payload,
                )
            except ValidationError as exc:
                message = (
                    "Ocean search payload was rejected. "
                    "If your account uses a different search schema, set OCEAN_SEARCH_PAYLOAD_OVERRIDE. "
                    f"Original error: {exc}"
                )
                raise ValidationError("ocean", message, status_code=exc.status_code, response_body=exc.response_body) from exc

            body = result.json_data or {}
            pages.append(body)

            page_companies = [
                self._normalize_company(item)
                for item in body.get("companies", [])
                if item.get("company", {}).get("domain", "").lower() != seed_domain.lower()
            ]
            companies.extend(page_companies)

            search_after = body.get("searchAfter")
            if not search_after or not body.get("companies"):
                break

        return companies[:limit], pages

    def _build_payload(self, *, seed_domain: str, limit: int, search_after: str | None) -> dict[str, Any]:
        override_payload = self.settings.parse_ocean_override_payload(seed_domain)
        if override_payload:
            payload = dict(override_payload)
            payload.setdefault("fields", self.settings.ocean_search_fields)
            payload["size"] = min(limit, self.settings.ocean_page_size)
            if search_after:
                payload["searchAfter"] = search_after
            return payload

        payload: dict[str, Any] = {
    "size": min(limit, self.settings.ocean_page_size),
    "fields": self.settings.ocean_search_fields,
    "companiesFilters": {
        "lookalikeDomains": [seed_domain],
        "excludeDomains": [seed_domain],
    },
}
        if search_after:
            payload["searchAfter"] = search_after
        return payload

    def _normalize_company(self, item: dict[str, Any]) -> CompanyCandidate:
        company = item.get("company", {})
        return CompanyCandidate(
            domain=company["domain"].lower(),
            name=company.get("name") or company.get("legalName"),
            website=company.get("rootUrl"),
            linkedin_url=dot_get(company, "medias.linkedin.url"),
            description=compact_whitespace(company.get("description")),
            relevance=item.get("relevance"),
            raw=item,
        )
