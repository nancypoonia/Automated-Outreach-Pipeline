from __future__ import annotations

from collections.abc import Iterable

from models.company import CompanyCandidate
from models.email import VerifiedEmailRecord
from models.prospect import ProspectCandidate


def dedupe_companies(companies: Iterable[CompanyCandidate]) -> list[CompanyCandidate]:
    seen: set[str] = set()
    deduped: list[CompanyCandidate] = []
    for company in companies:
        key = company.domain.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(company)
    return deduped


def dedupe_prospects(prospects: Iterable[ProspectCandidate]) -> list[ProspectCandidate]:
    seen: set[tuple[str, str, str]] = set()
    deduped: list[ProspectCandidate] = []
    for prospect in prospects:
        key = (
            (prospect.linkedin_url or "").lower(),
            prospect.full_name.lower(),
            prospect.company_domain.lower(),
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(prospect)
    return deduped


def dedupe_emails(records: Iterable[tuple[ProspectCandidate, VerifiedEmailRecord]]) -> list[tuple[ProspectCandidate, VerifiedEmailRecord]]:
    seen: set[str] = set()
    deduped: list[tuple[ProspectCandidate, VerifiedEmailRecord]] = []
    for prospect, record in records:
        key = record.email.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append((prospect, record))
    return deduped
