"""Tests for shared ScopedHttpClient in core/http_client.py."""

from __future__ import annotations

import time
import httpx
import pytest

from core.http_client import ScopeViolationError, ScopedHttpClient


def test_in_scope_url_passes() -> None:
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text="ok"))
    with ScopedHttpClient(allowed_host="example.com", requests_per_second=0, transport=transport) as client:
        resp = client.request("GET", "https://example.com/index.html")
        assert resp.status_code == 200
        assert resp.text == "ok"


def test_out_of_scope_url_raises() -> None:
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text="ok"))
    with ScopedHttpClient(allowed_host="example.com", requests_per_second=0, transport=transport) as client:
        with pytest.raises(ScopeViolationError):
            client.request("GET", "https://evil.com/steal")


def test_rate_limiter_enforces_interval() -> None:
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text="ok"))
    with ScopedHttpClient(allowed_host="example.com", requests_per_second=20.0, transport=transport) as client:
        client.request("GET", "https://example.com/1")
        start = time.monotonic()
        client.request("GET", "https://example.com/2")
        elapsed = time.monotonic() - start
        assert elapsed >= 0.04  # ~0.05s for 20 req/s
