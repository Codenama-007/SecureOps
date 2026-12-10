"""Tests for Step 4: Formatting JS bundles with jsbeautifier."""

from __future__ import annotations

import hashlib

from tools.frontend.bundles import analyze_bundles


def test_minified_xss_sink_matches_after_formatting_and_preserves_original_hash() -> None:
    minified = "function f(x){el.innerHTML=x}"
    expected_hash = hashlib.sha256(minified.encode("utf-8")).hexdigest()
    findings = analyze_bundles({"https://example.com/app.min.js": minified})
    xss_findings = [f for f in findings if "innerHTML" in f.evidence or "XSS" in f.description]
    assert len(xss_findings) >= 1
    assert expected_hash in (xss_findings[0].context or "")
