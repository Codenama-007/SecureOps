"""Offline tests for browser authorization and session checks (Step 3.6)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.browser.checks import check_idor, check_session_invalidation, scan_storage_secrets


def test_storage_secrets_redacted_and_never_exposed():
    raw_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.payload.sig"
    findings = scan_storage_secrets(
        "https://app.example.com",
        local_storage={"auth_token": raw_token, "theme": "dark"},
        session_storage={"session_secret": "s3cr3t_val"},
    )
    assert len(findings) == 2
    for f in findings:
        assert raw_token not in f.evidence
        assert "s3cr3t_val" not in f.evidence
        assert "[REDACTED]" in f.evidence


def test_idor_with_no_owned_resources_returns_empty():
    assert check_idor(context_b=object(), account_a_resources=[]) == []


def test_session_invalidation_with_no_cookies_returns_empty():
    assert check_session_invalidation(browser=object(), protected_url="https://app.example.com/me", captured_cookies=[]) == []
