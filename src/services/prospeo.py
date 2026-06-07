from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from itertools import islice
from typing import Any, Iterable, TypeVar

from config.settings import Settings
from models.company import CompanyCandidate
from models.email import VerifiedEmailRecord
from models.prospect import ProspectCandidate
from utils.http import HttpClient
from utils.normalization import compact_whitespace


T = TypeVar("T")


def _batched(items: Iterable[T], batch_size: int) -> Iterable[list[T]]:
    iterator = iter(items)
    while batch := list(islice(iterator, batch_size)):
        yield batch


@dataclass
class ProspeoEmailEnrichmentResult:
    resolved: list[tuple[ProspectCandidate, VerifiedEmailRecord]]
    raw_responses: list[dict[str, Any]]
    failures: list[dict[str, Any]]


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

    def enrich_verified_emails(self, prospects: list[ProspectCandidate]) -> ProspeoEmailEnrichmentResult:
        if not prospects:
            return ProspeoEmailEnrichmentResult(resolved=[], raw_responses=[], failures=[])

        resolved: list[tuple[ProspectCandidate, VerifiedEmailRecord]] = []
        raw_responses: list[dict[str, Any]] = []
        failures: list[dict[str, Any]] = []
        pending: list[tuple[str, ProspectCandidate]] = []

        for index, prospect in enumerate(prospects, start=1):
            direct_record, _ = self._extract_verified_email_from_person((prospect.raw or {}).get("person", {}))
            if direct_record is not None:
                resolved.append((prospect, direct_record))
                continue
            pending.append((f"prospect-{index}", prospect))

        for batch in _batched(pending, self.settings.prospeo_enrich_batch_size):
            payload = {
                "only_verified_email": True,
                "data": [
                    self._build_enrichment_datapoint(identifier=identifier, prospect=prospect)
                    for identifier, prospect in batch
                ],
            }
            result = self.http_client.request(
                provider="prospeo",
                method="POST",
                url=f"{self.settings.prospeo_api_base_url}/bulk-enrich-person",
                headers=self.headers,
                json_body=payload,
            )
            body = result.json_data or {}
            raw_responses.append(body)

            batch_lookup = {identifier: prospect for identifier, prospect in batch}
            matched_identifiers: set[str] = set()

            for matched in body.get("matched", []):
                identifier = matched.get("identifier")
                if not identifier or identifier not in batch_lookup:
                    continue
                matched_identifiers.add(identifier)
                email_record, failure_reason = self._extract_verified_email_from_person(matched.get("person", {}))
                if email_record is None:
                    failures.append(
                        {
                            "prospect": batch_lookup[identifier].full_name,
                            "error": failure_reason or "email_missing",
                            "identifier": identifier,
                        }
                    )
                    continue
                resolved.append((batch_lookup[identifier], email_record))

            for identifier in body.get("not_matched", []):
                prospect = batch_lookup.get(identifier)
                if prospect is None:
                    continue
                matched_identifiers.add(identifier)
                failures.append(
                    {
                        "prospect": prospect.full_name,
                        "error": "Prospeo could not find a verified email for this prospect.",
                        "identifier": identifier,
                    }
                )

            for identifier in body.get("invalid_datapoints", []):
                prospect = batch_lookup.get(identifier)
                if prospect is None:
                    continue
                matched_identifiers.add(identifier)
                failures.append(
                    {
                        "prospect": prospect.full_name,
                        "error": "Prospeo rejected the enrichment input for this prospect.",
                        "identifier": identifier,
                    }
                )

            for identifier, prospect in batch:
                if identifier in matched_identifiers:
                    continue
                failures.append(
                    {
                        "prospect": prospect.full_name,
                        "error": "Prospeo enrichment returned an unexpected response for this prospect.",
                        "identifier": identifier,
                    }
                )

        return ProspeoEmailEnrichmentResult(
            resolved=resolved,
            raw_responses=raw_responses,
            failures=failures,
        )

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

    def _build_enrichment_datapoint(self, *, identifier: str, prospect: ProspectCandidate) -> dict[str, Any]:
        payload: dict[str, Any] = {"identifier": identifier}

        if prospect.provider_person_id:
            payload["person_id"] = prospect.provider_person_id
        if prospect.linkedin_url:
            payload["linkedin_url"] = prospect.linkedin_url
        if prospect.full_name:
            payload["full_name"] = prospect.full_name
        if prospect.first_name:
            payload["first_name"] = prospect.first_name
        if prospect.last_name:
            payload["last_name"] = prospect.last_name
        if prospect.company_name:
            payload["company_name"] = prospect.company_name
        if prospect.company_domain and prospect.company_domain != "unknown-domain":
            payload["company_website"] = prospect.company_domain

        return payload

    def _extract_verified_email_from_person(
        self,
        person: dict[str, Any],
    ) -> tuple[VerifiedEmailRecord | None, str | None]:
        if not person:
            return None, "email_missing"

        email_block = person.get("email")
        if not isinstance(email_block, dict):
            return None, "email_missing"

        status = email_block.get("status")
        if not self._status_is_verified(status):
            return None, "email_not_verified"

        if email_block.get("revealed") is not True:
            return None, "email_not_revealed"

        email_value = email_block.get("email")
        if not isinstance(email_value, str):
            return None, "email_missing"

        email_value = email_value.strip()
        if not email_value or "@" not in email_value:
            return None, "email_missing"

        if "*" in email_value:
            return None, "email_masked"

        return (
            VerifiedEmailRecord(
                email=email_value,
                status=str(status or "VERIFIED"),
                confidence=email_block.get("verification_method"),
                source="prospeo",
                raw=person,
            ),
            None,
        )

    def _status_is_verified(self, value: Any) -> bool:
        if value is None:
            return False
        return str(value).strip().upper() == "VERIFIED"
