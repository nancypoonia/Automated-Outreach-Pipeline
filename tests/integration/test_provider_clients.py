from models.company import CompanyCandidate
from models.email import EmailDraft, VerifiedEmailRecord
from models.prospect import ProspectCandidate
from services.brevo import BrevoClient
from services.ocean import OceanClient
from services.prospeo import ProspeoClient


def test_ocean_client_builds_search_request_and_normalizes(settings, logger):
    from conftest import FakeHttpClient, make_http_result

    fake_http = FakeHttpClient(
        [
            make_http_result(
                {
                    "companies": [
                        {
                            "relevance": "A",
                            "company": {
                                "domain": "peer.io",
                                "name": "Peer",
                                "rootUrl": "https://peer.io",
                                "description": "Peer company",
                                "medias": {"linkedin": {"url": "https://linkedin.com/company/peer"}},
                            },
                        }
                    ],
                    "searchAfter": None,
                }
            )
        ]
    )
    client = OceanClient(settings, fake_http, logger)

    companies, _ = client.find_similar_companies("acme.com", 5)

    assert companies[0].domain == "peer.io"
    assert fake_http.calls[0]["json_body"]["companiesFilters"]["lookalikeDomains"] == ["acme.com"]


def test_prospeo_client_normalizes_results(settings, logger):
    from conftest import FakeHttpClient, make_http_result

    fake_http = FakeHttpClient(
        [
            make_http_result(
                {
                    "results": [
                        {
                            "person": {
                                "first_name": "Jane",
                                "last_name": "Doe",
                                "linkedin_url": "https://linkedin.com/in/jane-doe",
                                "current_job_title": "VP Sales",
                                "person_id": "abc123",
                            },
                            "company": {"domain": "peer.io", "name": "Peer"},
                        }
                    ],
                    "pagination": {"current_page": 1, "total_page": 1},
                }
            )
        ]
    )
    client = ProspeoClient(settings, fake_http, logger)

    prospects, _ = client.find_decision_makers([CompanyCandidate(domain="peer.io", name="Peer")], 2)

    assert prospects[0].full_name == "Jane Doe"
    assert prospects[0].company_domain == "peer.io"
    assert prospects[0].provider_person_id == "abc123"


def test_prospeo_client_enrichs_verified_emails(settings, logger):
    from conftest import FakeHttpClient, make_http_result

    prospect = ProspectCandidate(
        full_name="Jane Doe",
        first_name="Jane",
        last_name="Doe",
        linkedin_url="https://linkedin.com/in/jane-doe",
        company_domain="peer.io",
        company_name="Peer",
        provider_person_id="abc123",
        raw={"person": {"person_id": "abc123"}},
    )
    fake_http = FakeHttpClient(
        [
            make_http_result(
                {
                    "matched": [
                        {
                            "identifier": "prospect-1",
                            "person": {
                                "person_id": "abc123",
                                "email": {
                                    "status": "VERIFIED",
                                    "revealed": True,
                                    "email": "jane@peer.io",
                                    "verification_method": "BOUNCEBAN",
                                },
                            },
                            "company": {"domain": "peer.io", "name": "Peer"},
                        }
                    ],
                    "not_matched": [],
                    "invalid_datapoints": [],
                    "total_cost": 1,
                }
            )
        ]
    )
    client = ProspeoClient(settings, fake_http, logger)

    enrichment = client.enrich_verified_emails([prospect])

    assert len(enrichment.resolved) == 1
    assert enrichment.resolved[0][1].email == "jane@peer.io"
    assert fake_http.calls[0]["json_body"]["only_verified_email"] is True
    assert fake_http.calls[0]["json_body"]["data"][0]["person_id"] == "abc123"


def test_brevo_client_builds_sandbox_payload(settings, logger):
    from conftest import FakeHttpClient, make_http_result

    fake_http = FakeHttpClient([make_http_result({"messageId": "msg-1"}, status_code=201)])
    client = BrevoClient(settings, fake_http, logger)

    result = client.send_email(
        run_id="run-1",
        company=CompanyCandidate(domain="peer.io", name="Peer"),
        prospect=ProspectCandidate(full_name="Jane Doe", company_domain="peer.io"),
        recipient=VerifiedEmailRecord(email="jane@peer.io"),
        draft=EmailDraft(subject="Hello", text_body="Hi", html_body="<p>Hi</p>"),
        dry_run=False,
        template_params={},
    )

    sent_payload = fake_http.calls[0]["json_body"]
    assert result.message_id == "msg-1"
    assert sent_payload["headers"]["X-Sib-Sandbox"] == "drop"
    assert sent_payload["to"][0]["email"] == "jane@peer.io"
