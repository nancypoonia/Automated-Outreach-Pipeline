from models.company import CompanyCandidate
from models.prospect import ProspectCandidate
from services.personalizer import PersonalizationService


def test_personalizer_builds_deterministic_email(settings):
    service = PersonalizationService(settings)
    draft = service.build_email(
        seed_domain="acme.com",
        company=CompanyCandidate(domain="sample.io", name="Sample"),
        prospect=ProspectCandidate(
            full_name="Jane Doe",
            first_name="Jane",
            role="VP Sales",
            company_domain="sample.io",
        ),
    )

    assert "Sample" in draft.subject
    assert "acme.com" in draft.text_body
    assert "VP Sales" in draft.text_body
    assert "<html>" in draft.html_body
