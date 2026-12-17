"""Offline tests for Priority 4: redaction consistency."""

from security.redaction import redact_text
from tools.browser.checks import _redact


def test_fake_key_never_appears_in_browser_redact():
    fake_key = "sk-proj-1234567890abcdef1234567890abcdef"
    redacted = _redact(f"Found key {fake_key} in storage")
    assert fake_key not in redacted
    assert fake_key[:4] not in redacted
    assert fake_key[-4:] not in redacted


def test_secops_pass_a_never_appears_in_output(monkeypatch):
    secret_pw = "MySuperSecretPassA_98765!"
    monkeypatch.setenv("SECOPS_PASS_A", secret_pw)
    redacted = redact_text(f"Login failed with password={secret_pw}")
    assert secret_pw not in redacted
