from services.eazyreach import EazyreachClient


def test_eazyreach_adapter_extracts_verified_email_heuristically(settings, logger):
    client = EazyreachClient(settings, http_client=None, logger=logger)  # type: ignore[arg-type]
    payload = {
        "data": {
            "verified_email": "jane@example.com",
            "status": "VERIFIED",
        }
    }

    result = client._extract_verified_email(payload)
    assert result is not None
    assert result.email == "jane@example.com"
