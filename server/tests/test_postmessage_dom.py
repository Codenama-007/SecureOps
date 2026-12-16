"""Offline tests for postMessage and DOM security analysis (Step 1.3)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.frontend.analyzers import check_postmessage_and_dom
from tools.frontend.models import CrawlData


def _make_crawl(scripts: list[str]) -> CrawlData:
    return CrawlData(
        url="https://example.com",
        final_url="https://example.com",
        inline_scripts=scripts,
    )


def test_validated_origin_and_safe_handling_not_flagged():
    script = """
    window.addEventListener('message', (event) => {
        if (event.origin !== 'https://trusted.example.com') return;
        if (typeof event.data !== 'object' || !event.data) return;
        document.getElementById('out').textContent = event.data.label;
    });
    """
    findings = check_postmessage_and_dom(_make_crawl([script]))
    assert findings == []


def test_allowlist_comparison_not_flagged():
    script = """
    const ALLOWED_ORIGINS = ['https://app.example.com'];
    window.addEventListener('message', (event) => {
        if (!ALLOWED_ORIGINS.includes(event.origin)) return;
        console.log(event.data);
    });
    """
    findings = check_postmessage_and_dom(_make_crawl([script]))
    assert findings == []


def test_missing_origin_validation_with_sink_flagged_high():
    script = """
    window.addEventListener('message', (event) => {
        document.getElementById('panel').innerHTML = event.data;
    });
    """
    findings = check_postmessage_and_dom(_make_crawl([script]))
    assert len(findings) == 1
    assert findings[0].severity == "high"
    assert findings[0].confidence == "potential"
    assert "event.origin validation" in findings[0].evidence


def test_malformed_listener_does_not_crash():
    script = "window.addEventListener('message', /* incomplete"
    findings = check_postmessage_and_dom(_make_crawl([script]))
    assert len(findings) == 1
    assert findings[0].confidence == "potential"
