from __future__ import annotations

import logging
from uuid import uuid4

from config.settings import Settings
from models.company import CompanyCandidate
from models.email import EmailDraft, EmailSendResult, VerifiedEmailRecord
from models.prospect import ProspectCandidate
from utils.http import HttpClient


class BrevoClient:
    def __init__(self, settings: Settings, http_client: HttpClient, logger: logging.Logger) -> None:
        self.settings = settings
        self.http_client = http_client
        self.logger = logger

    @property
    def headers(self) -> dict[str, str]:
        return {
            "accept": "application/json",
            "api-key": self.settings.brevo_api_key or "",
            "content-type": "application/json",
        }

    def send_email(
        self,
        *,
        run_id: str,
        company: CompanyCandidate,
        prospect: ProspectCandidate,
        recipient: VerifiedEmailRecord,
        draft: EmailDraft,
        dry_run: bool,
        template_params: dict[str, str] | None = None,
    ) -> EmailSendResult:
        payload = self._build_payload(
            run_id=run_id,
            company=company,
            prospect=prospect,
            recipient=recipient,
            draft=draft,
            dry_run=dry_run,
            template_params=template_params or {},
        )
        result = self.http_client.request(
            provider="brevo",
            method="POST",
            url=f"{self.settings.brevo_api_base_url}/v3/smtp/email",
            headers=self.headers,
            json_body=payload,
        )
        body = result.json_data or {}
        message_id = body.get("messageId")
        if not message_id and isinstance(body.get("messageIds"), list) and body["messageIds"]:
            message_id = body["messageIds"][0]
        return EmailSendResult(
            recipient=recipient.email,
            status="accepted",
            message_id=message_id,
            raw=body,
        )

    def _build_payload(
        self,
        *,
        run_id: str,
        company: CompanyCandidate,
        prospect: ProspectCandidate,
        recipient: VerifiedEmailRecord,
        draft: EmailDraft,
        dry_run: bool,
        template_params: dict[str, str],
    ) -> dict:
        request_headers = {
            "Idempotency-Key": str(uuid4()),
        }
        if dry_run or self.settings.brevo_use_sandbox:
            request_headers["X-Sib-Sandbox"] = "drop"

        payload: dict = {
            "sender": {
                "email": self.settings.brevo_sender_email,
                "name": self.settings.brevo_sender_name,
            },
            "to": [{"email": recipient.email, "name": prospect.full_name}],
            "headers": request_headers,
            "tags": [f"run:{run_id}", f"company:{company.domain}", "source:automated-outreach"],
        }

        if self.settings.brevo_reply_to_email:
            payload["replyTo"] = {"email": self.settings.brevo_reply_to_email}

        if self.settings.brevo_template_id:
            payload["templateId"] = self.settings.brevo_template_id
            payload["params"] = template_params
            payload["subject"] = draft.subject
        else:
            payload["subject"] = draft.subject
            payload["textContent"] = draft.text_body
            payload["htmlContent"] = draft.html_body

        return payload
