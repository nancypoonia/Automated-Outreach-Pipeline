from services.brevo import BrevoClient
from services.checkpoint import CheckpointService
from services.ocean import OceanClient
from services.orchestrator import PipelineOrchestrator
from services.personalizer import PersonalizationService
from services.prospeo import ProspeoClient


def test_orchestrator_dry_run_persists_artifacts(settings, logger, console):
    from conftest import FakeHttpClient, make_http_result

    fake_http = FakeHttpClient(
        [
            make_http_result({"availableDomains": ["acme.com"]}),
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
            ),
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
            ),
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
            ),
        ]
    )

    orchestrator = PipelineOrchestrator(
        settings=settings,
        logger=logger,
        console=console,
        ocean_client=OceanClient(settings, fake_http, logger),
        prospeo_client=ProspeoClient(settings, fake_http, logger),
        brevo_client=BrevoClient(settings, fake_http, logger),
        personalization_service=PersonalizationService(settings),
        checkpoint_service=CheckpointService(console, settings),
    )

    result = orchestrator.run("acme.com", dry_run=True)

    assert result.prepared_count == 1
    assert result.sent_count == 0
    assert (result.artifact_store.run_dir / "11_prepared_outreach.json").exists()
