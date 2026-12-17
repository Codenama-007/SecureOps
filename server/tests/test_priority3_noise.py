"""Offline tests for Priority 3: frontend and backend noise."""

import httpx
import pytest

from tools.backend.blackbox import run_blackbox_probes
from tools.frontend.analyzers import check_cors_policy
from tools.frontend.bundles import analyze_bundles
from tools.frontend.models import CrawlData


def test_innerhtml_in_comment_produces_no_finding_assignment_does():
    comment_js = "// Avoid using innerHTML in untrusted contexts\nconst x = el.innerHTML;"
    assign_js = "el.innerHTML = userInput;"

    res_comment = analyze_bundles({"https://api.example.com/a.js": comment_js})
    assert [f for f in res_comment if "XSS" in f.id] == []

    res_assign = analyze_bundles({"https://api.example.com/b.js": assign_js})
    xss_findings = [f for f in res_assign if f.id.startswith("FE-BUNDLE-XSS-")]
    assert len(xss_findings) == 1
    assert xss_findings[0].severity == "medium"
    assert xss_findings[0].confidence == "potential"


def test_blocked_backend_target_appears_in_blocked_by_policy(monkeypatch):
    import socket

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, family=0, type=0, proto=0, flags=0: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port or 443))
        ],
    )
    report: dict = {}
    findings = run_blackbox_probes("https://api.example.com", ["https://api.example.com/"], report=report)
    assert findings == []
    assert "https://api.example.com/" in report.get("blocked_by_policy", [])


def test_cors_probe_error_is_not_silently_swallowed():
    def handler(request: httpx.Request) -> httpx.Response:
        raise RuntimeError("boom")

    class _FakeClient:
        def request(self, method, url, **kwargs):
            raise RuntimeError("boom")

    crawl = CrawlData(url="https://api.example.com/api/me", final_url="https://api.example.com/api/me")
    with pytest.raises(RuntimeError, match="boom"):
        check_cors_policy(crawl, client=_FakeClient())
