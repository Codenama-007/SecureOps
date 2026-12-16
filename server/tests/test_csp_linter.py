"""Offline tests for CSP policy linter (Step 1.4)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.frontend.analyzers import check_csp_policy
from tools.frontend.models import CrawlData


def _make_crawl(headers: dict[str, str] | None = None, meta_tags: list[dict] | None = None) -> CrawlData:
    return CrawlData(
        url="https://example.com",
        final_url="https://example.com",
        headers=headers or {},
        meta_tags=meta_tags or [],
    )


def test_secure_csp_produces_no_findings():
    csp = "default-src 'none'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    findings = check_csp_policy(_make_crawl(headers={"Content-Security-Policy": csp}))
    assert findings == []


def test_unsafe_directives_and_wildcards_flagged():
    csp = "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval' https:*"
    findings = check_csp_policy(_make_crawl(headers={"Content-Security-Policy": csp}))
    assert len(findings) == 1
    assert findings[0].severity == "medium"
    assert "'unsafe-inline'" in findings[0].evidence
    assert "'unsafe-eval'" in findings[0].evidence
    assert "wildcard" in findings[0].evidence


def test_absent_csp_returns_empty():
    assert check_csp_policy(_make_crawl()) == []


def test_meta_only_csp_reports_source():
    meta = [{"http_equiv": "Content-Security-Policy", "content": "default-src 'self'; base-uri 'self'"}]
    findings = check_csp_policy(_make_crawl(meta_tags=meta))
    assert any("meta" in f.evidence.lower() for f in findings)


def test_multiple_and_malformed_policies_handled_safely():
    csp = ";;; , default-src 'self'; script-src 'unsafe-inline'; base-uri 'self'"
    findings = check_csp_policy(_make_crawl(headers={"Content-Security-Policy": csp}))
    assert len(findings) == 1
    assert "'unsafe-inline'" in findings[0].evidence
