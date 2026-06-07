from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class PreflightCheck(BaseModel):
    name: str
    passed: bool
    detail: str
    blocking: bool = True


class StageSummary(BaseModel):
    stage: str
    success: bool
    item_count: int = 0
    message: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class RunContext(BaseModel):
    run_id: str = Field(default_factory=lambda: str(uuid4()))
    seed_domain: str
    dry_run: bool = False
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PipelineArtifacts(BaseModel):
    run_context: RunContext
    preflight: list[PreflightCheck] = Field(default_factory=list)
    stage_summaries: list[StageSummary] = Field(default_factory=list)
