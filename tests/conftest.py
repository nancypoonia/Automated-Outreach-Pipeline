from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from rich.console import Console

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from config.settings import Settings  # noqa: E402
from utils.http import HttpResult  # noqa: E402
from utils.rate_limit import RateLimitState  # noqa: E402


class FakeHttpClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, **kwargs):
        self.calls.append(kwargs)
        if not self.responses:
            raise AssertionError("No fake HTTP responses remain for this test.")
        next_item = self.responses.pop(0)
        if isinstance(next_item, Exception):
            raise next_item
        return next_item


def make_http_result(payload, *, status_code: int = 200, headers: dict | None = None) -> HttpResult:
    return HttpResult(
        status_code=status_code,
        headers=headers or {},
        json_data=payload,
        text=json.dumps(payload),
        latency_ms=12,
        rate_limit=RateLimitState(),
    )


@pytest.fixture
def settings() -> Settings:
    case_root = ROOT / "test_output" / str(uuid4())
    case_root.mkdir(parents=True, exist_ok=True)
    return Settings(
        log_dir=case_root / "logs",
        data_dir=case_root / "runs",
        ocean_api_token="ocean-token",
        prospeo_api_key="prospeo-key",
        eazyreach_api_key="eazyreach-key",
        eazyreach_api_base_url="https://api.eazyreach.test",
        eazyreach_email_endpoint_path="/v1/email/reveal",
        brevo_api_key="brevo-key",
        brevo_sender_email="demo@example.com",
        brevo_sender_name="Demo Sender",
        brevo_use_sandbox=True,
    )


@pytest.fixture
def logger() -> logging.Logger:
    logger = logging.getLogger("outreach-pipeline-tests")
    logger.handlers.clear()
    logger.setLevel("DEBUG")
    logger.addHandler(logging.NullHandler())
    return logger


@pytest.fixture
def console() -> Console:
    return Console(record=True)
