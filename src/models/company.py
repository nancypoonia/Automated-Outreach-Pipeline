from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class CompanyCandidate(BaseModel):
    model_config = ConfigDict(extra="allow")

    domain: str
    name: str | None = None
    website: str | None = None
    linkedin_url: str | None = None
    description: str | None = None
    relevance: str | None = None
    source: str = "ocean"
    raw: dict = Field(default_factory=dict)
