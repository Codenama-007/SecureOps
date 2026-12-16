"""Offline tests for CORS policy analyzer (Step 1.5)."""

import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.http_client import ScopedHttpClient
from tools.frontend.analyzers import check_cors_policy
from tools.frontend.models import CrawlData


def _make_crawl(headers: dict[str, str] | None = None) -> CrawlData:
    return CrawlData(
        url="https://example.com/api/me",
        final_url="https://example.com/api/me",
        headers=headers or {},
    )


def test_absent_cors_headers_returns_empty():
    assert check_cors_policy(_make_crawl()) == []


def test_fixed_trusted_origin_returns_empty():
    findings = check_cors_policy(_make_crawl({
        "Access-Control-Allow-Origin": "https://app.example.com",
        "Access-Control-Allow-Credentials": "true",
        "Vary": "Origin",
    }))
    assert findings == []


def test_wildcard_without_credentials_is_info():
    findings = check_cors_policy(_make_crawl({"Access-Control-Allow-Origin": "*"}))
    assert len(findings) == 1
    assert findings[0].severity == "info"


def test_wildcard_with_credentials_is_medium():
    findings = check_cors_policy(_make_crawl({
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Credentials": "true",
    }))
    assert len(findings) == 1
    assert findings[0].severity == "medium"


def test_reflected_origin_with_credentials_via_scoped_client():
    def handler(request: httpx.Request) -> httpx.Response:
        origin = request.headers.get("Origin", "")
        return httpx.Response(
            200,
            headers={
                "Access-Control-Allow-Origin": origin,
                "Access-Control-Allow-Credentials": "true",
            },
        )

    transport = httpx.MockTransport(handler)
    with ScopedHttpClient(allowed_host="example.com", requests_per_second=0, transport=transport) as client:
        findings = check_cors_policy(_make_crawl(), client=client)

    assert len(findings) == 1
    assert findings[0].severity == "high"
    assert "Vary: Origin" in findings[0].evidence


def test_malformed_acao_flagged_low():
    findings = check_cors_policy(_make_crawl({
        "Access-Control-Allow-Origin": "https://a.example.com, https://b.example.com",
    }))
    assert len(findings) == 1
    assert findings[0].severity == "low"
