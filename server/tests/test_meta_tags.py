"""Tests for Step 3: Meta tag collection and CSP meta tag handling."""

from __future__ import annotations

from tools.frontend.analyzers import check_security_headers
from tools.frontend.models import CrawlData


def test_csp_meta_tag_suppresses_fe_hdr_001() -> None:
    data = CrawlData(
        url="https://example.com",
        final_url="https://example.com",
        headers={},
        meta_tags=[{"name": "", "http_equiv": "Content-Security-Policy", "content": "default-src 'self'"}],
    )
    findings = check_security_headers(data)
    ids = [f.id for f in findings]
    assert "FE-HDR-001" not in ids


def test_no_csp_meta_tag_keeps_fe_hdr_001() -> None:
    data = CrawlData(
        url="https://example.com",
        final_url="https://example.com",
        headers={},
        meta_tags=[],
    )
    findings = check_security_headers(data)
    ids = [f.id for f in findings]
    assert "FE-HDR-001" in ids


def test_crawl_data_without_meta_tags_does_not_raise() -> None:
    data = CrawlData(url="https://example.com", final_url="https://example.com", headers={})
    assert data.meta_tags == []
    findings = check_security_headers(data)
    assert any(f.id == "FE-HDR-001" for f in findings)
