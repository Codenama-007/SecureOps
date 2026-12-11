"""Regression tests for BrowserAgent helpers."""

from __future__ import annotations

from unittest.mock import MagicMock

from tools.browser.agent import BrowserAgent


def test_run_secret_scan_returns_list_not_none() -> None:
    page = MagicMock()
    page.content.return_value = '<html><script>const api_key = "abcdefghijklmnopqrstuvwxyz12";</script></html>'
    page.goto.return_value = None

    context = MagicMock()
    context.new_page.return_value = page

    result = BrowserAgent._run_secret_scan(context, "https://example.com/")

    assert isinstance(result, list)
    assert result is not None
    page.close.assert_called_once()
