from utils.domain import normalize_domain


def test_normalize_domain_strips_scheme_and_www():
    assert normalize_domain("https://www.Example.com/path") == "example.com"
