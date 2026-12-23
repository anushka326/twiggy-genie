"""Authenticated, per-user SDK client for remote tools. No access to server services."""
from urllib.parse import urlsplit

import httpx2
from mcp import Client


def endpoint(base_url: str) -> str:
    parts = urlsplit(base_url)
    local = parts.hostname in {"localhost", "127.0.0.1", "::1"}
    if (not parts.hostname or parts.username is not None or parts.query or parts.fragment
            or parts.path not in ("", "/") or "\\" in base_url
            or not (parts.scheme == "https" or (local and parts.scheme == "http"))):
        raise ValueError("Use a trusted HTTPS base URL or loopback HTTP without path or credentials.")
    return base_url.rstrip("/") + "/mcp"


class _Bearer(httpx2.Auth):
    def __init__(self, url: str, token: str):
        self._url = httpx2.URL(url)
        self._token = token

    def auth_flow(self, request):
        if request.url != self._url:
            raise ValueError("Refusing to send credentials to a different endpoint.")
        request.headers["Authorization"] = "Bearer " + self._token
        yield request


def connect(base_url: str, token: str, *, legacy: bool = False) -> Client:
    """Use inside an async with block. The trusted application supplies both values."""
    url = endpoint(base_url)
    return Client(url, auth=_Bearer(url, token), mode="legacy" if legacy else "auto",
                  read_timeout_seconds=60, cache=None)
