from __future__ import annotations

from html import escape

from config.settings import Settings
from models.company import CompanyCandidate
from models.email import EmailDraft
from models.prospect import ProspectCandidate


class PersonalizationService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def build_email(
        self,
        *,
        seed_domain: str,
        company: CompanyCandidate,
        prospect: ProspectCandidate,
    ) -> EmailDraft:
        first_name = prospect.first_name or prospect.full_name.split()[0]
        company_name = company.name or prospect.company_name or company.domain
        role = prospect.role or "team"
        sender_name = self.settings.brevo_sender_name or "Growth Team"

        subject = self._build_subject(company_name=company_name, role=role)

        text_body = (
            f"Hi {first_name},\n\n"
            f"I came across {company_name} while researching companies similar to {seed_domain}.\n\n"
            f"Given your role as {role}, I thought you might appreciate a simple idea: "
            f"use one workflow to identify similar accounts, find decision-makers, verify work emails, "
            f"and launch personalized outreach without manual handoffs.\n\n"
            f"If this sounds relevant, I can send a short breakdown tailored to {company_name}.\n\n"
            f"Best,\n{sender_name}"
        )

        html_body = (
            "<html><body>"
            f"<p>Hi {escape(first_name)},</p>"
            f"<p>I came across {escape(company_name)} while researching companies similar to {escape(seed_domain)}.</p>"
            f"<p>Given your role as {escape(role)}, I thought you might appreciate a simple idea: "
            "use one workflow to identify similar accounts, find decision-makers, verify work emails, "
            "and launch personalized outreach without manual handoffs.</p>"
            f"<p>If this sounds relevant, I can send a short breakdown tailored to {escape(company_name)}.</p>"
            f"<p>Best,<br>{escape(sender_name)}</p>"
            "</body></html>"
        )

        return EmailDraft(subject=subject, text_body=text_body, html_body=html_body)

    def build_template_params(
        self,
        *,
        seed_domain: str,
        company: CompanyCandidate,
        prospect: ProspectCandidate,
        draft: EmailDraft,
    ) -> dict[str, str]:
        return {
            "seed_domain": seed_domain,
            "company_name": company.name or company.domain,
            "company_domain": company.domain,
            "prospect_name": prospect.full_name,
            "first_name": prospect.first_name or prospect.full_name.split()[0],
            "role": prospect.role or "",
            "subject": draft.subject,
            "text_body": draft.text_body,
            "html_body": draft.html_body,
        }

    def _build_subject(self, *, company_name: str, role: str) -> str:
        if role and role.lower() != "team":
            return f"Idea for {company_name}'s {role}"
        return f"Quick idea for {company_name}"
