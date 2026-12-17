"""Tests for credential redaction in tool outputs."""

from __future__ import annotations

import pytest

import tools


class FakeFinding:
    def __init__(self, detail: str) -> None:
        self._detail = detail

    def model_dump(self) -> dict[str, str]:
        return {"detail": self._detail}


def test_tool_outputs_redact_fake_key(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_aws_key = "AKIA1234567890ABCDEF"

    monkeypatch.setattr(tools, "collect_frontend_data", lambda url: {})
    monkeypatch.setattr(tools, "run_all_analyzers", lambda data: [FakeFinding(f"frontend {fake_aws_key}")])
    monkeypatch.setattr(
        tools,
        "run_blackbox_probes",
        lambda target_url, endpoints=None: [FakeFinding(f"backend {fake_aws_key}")],
    )
    monkeypatch.setattr(
        tools,
        "run_browser_agent",
        lambda url, approval_callback=None: [FakeFinding(f"browser {fake_aws_key}")],
    )

    for output in (
        tools.frontend_scan.invoke({"url": "https://example.com"}),
        tools.backend_blackbox_scan.invoke({"target_url": "https://example.com"}),
        tools.browser_automation_scan.invoke({"url": "https://example.com"}),
    ):
        assert fake_aws_key not in output
        assert "[REDACTED:aws_access_key]" in output
