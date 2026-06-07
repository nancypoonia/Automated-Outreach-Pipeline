from models.company import CompanyCandidate
from models.email import VerifiedEmailRecord
from models.prospect import ProspectCandidate
from utils.dedupe import dedupe_companies, dedupe_emails, dedupe_prospects


def test_dedupe_companies_uses_domain():
    companies = [
        CompanyCandidate(domain="example.com", name="Example"),
        CompanyCandidate(domain="example.com", name="Example Duplicate"),
    ]
    assert len(dedupe_companies(companies)) == 1


def test_dedupe_prospects_uses_linkedin_name_company():
    prospects = [
        ProspectCandidate(
            full_name="Jane Doe",
            company_domain="example.com",
            linkedin_url="https://linkedin.com/in/jane",
        ),
        ProspectCandidate(
            full_name="Jane Doe",
            company_domain="example.com",
            linkedin_url="https://linkedin.com/in/jane",
        ),
    ]
    assert len(dedupe_prospects(prospects)) == 1


def test_dedupe_emails_uses_email_address():
    prospect = ProspectCandidate(full_name="Jane Doe", company_domain="example.com")
    pairs = [
        (prospect, VerifiedEmailRecord(email="jane@example.com")),
        (prospect, VerifiedEmailRecord(email="jane@example.com")),
    ]
    assert len(dedupe_emails(pairs)) == 1
