from __future__ import annotations

import logging
import math
from itertools import islice
from typing import Any, Iterable

from config.settings import Settings
from models.company import CompanyCandidate
from models.prospect import ProspectCandidate
from utils.http import HttpClient
from utils.normalization import compact_whitespace


def _batched(items: Iterable[str], batch_size: int) -> Iterable[list[str]]:
    iterator = iter(items)
    while batch := list(islice(iterator, batch_size)):
        yield batch


class ProspeoClient:
    def __init__(self, settings: Settings, http_client: HttpClient, logger: logging.Logger) -> None:
        self.settings = settings
        self.http_client = http_client
        self.logger = logger

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "X-KEY": self.settings.prospeo_api_key or "",
        }

    def find_decision_makers(
        self,
        companies: list[CompanyCandidate],
        per_company_limit: int,
    ) -> tuple[list[ProspectCandidate], list[dict[str, Any]]]:
        if not companies:
            return [], []

        websites = [company.domain for company in companies]
        pages: list[dict[str, Any]] = []
        prospects: list[ProspectCandidate] = []

        for batch in _batched(websites, self.settings.prospeo_company_batch_size):
            target_records = max(len(batch) * per_company_limit, 1)
            max_pages = max(1, math.ceil(target_records / self.settings.prospeo_page_size))

            for page in range(1, max_pages + 1):
                payload = {
                    "page": page,
                    "filters": {
                        "company": {"websites": {"include": batch}},
                        "person_seniority": {"include": self.settings.prospeo_seniorities},
                    },
                }
                result = self.http_client.request(
                    provider="prospeo",
                    method="POST",
                    url=f"{self.settings.prospeo_api_base_url}/search-person",
                    headers=self.headers,
                    json_body=payload,
                )
                body = result.json_data or {}
                pages.append(body)

                for item in body.get("results", []):
                    prospects.append(self._normalize_prospect(item))

                pagination = body.get("pagination", {})
                current_page = pagination.get("current_page", page)
                total_pages = pagination.get("total_page", page)
                if current_page >= total_pages:
                    break

        return prospects, pages

    def _normalize_prospect(self, item: dict[str, Any]) -> ProspectCandidate:
        person = item.get("person", {})
        company = item.get("company", {})
        first_name = person.get("first_name") or person.get("firstName")
        last_name = person.get("last_name") or person.get("lastName")
        full_name = (
            person.get("full_name")
            or person.get("name")
            or " ".join(part for part in [first_name, last_name] if part).strip()
            or "Unknown Prospect"
        )
        return ProspectCandidate(
            full_name=full_name,
            first_name=first_name,
            last_name=last_name,
            role=compact_whitespace(person.get("current_job_title") or person.get("jobTitle")),
            seniority=person.get("seniority") or person.get("current_job_seniority"),
            linkedin_url=person.get("linkedin_url") or person.get("linkedinUrl"),
            company_domain=(company.get("domain") or "").lower() or "unknown-domain",
            company_name=company.get("name"),
            provider_person_id=person.get("person_id") or person.get("id"),
            raw=item,
        )
