from __future__ import annotations

from urllib.parse import urlparse


def normalize_domain(raw_value: str) -> str:
    value = raw_value.strip().lower()
    if not value:
        raise ValueError("Domain cannot be empty.")

    if "://" not in value:
        value = f"https://{value}"

    parsed = urlparse(value)
    host = parsed.netloc or parsed.path
    host = host.split("@")[-1].split(":")[0].strip(".")
    if host.startswith("www."):
        host = host[4:]

    if "." not in host:
        raise ValueError(f"'{raw_value}' is not a valid company domain.")

    return host
