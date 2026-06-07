from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator


class VerifiedEmailRecord(BaseModel):
    model_config = ConfigDict(extra="allow")

    email: str
    status: str = "VERIFIED"
    confidence: str | None = None
    source: str = "eazyreach"
    raw: dict = Field(default_factory=dict)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or "." not in normalized.split("@")[-1]:
            raise ValueError("Verified email records must contain a valid email address.")
        return normalized


class EmailDraft(BaseModel):
    subject: str
    text_body: str
    html_body: str


class EmailSendResult(BaseModel):
    recipient: str
    status: str
    message_id: str | None = None
    provider: str = "brevo"
    raw: dict = Field(default_factory=dict)

    @field_validator("recipient")
    @classmethod
    def validate_recipient(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or "." not in normalized.split("@")[-1]:
            raise ValueError("Recipient must contain a valid email address.")
        return normalized


class PreparedOutreach(BaseModel):
    prospect: dict
    email: VerifiedEmailRecord
    draft: EmailDraft
