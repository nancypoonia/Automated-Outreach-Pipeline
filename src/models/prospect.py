from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ProspectCandidate(BaseModel):
    model_config = ConfigDict(extra="allow")

    full_name: str
    first_name: str | None = None
    last_name: str | None = None
    role: str | None = None
    seniority: str | None = None
    linkedin_url: str | None = None
    company_domain: str
    company_name: str | None = None
    provider_person_id: str | None = None
    source: str = "prospeo"
    raw: dict = Field(default_factory=dict)
