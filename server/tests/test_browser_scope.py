"""Offline tests for browser network scope enforcement (Step 3.2)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.browser.checks import attach_scope_route


class FakeRequest:
    def __init__(self, url: str) -> None:
        self.url = url


class FakeRoute:
    def __init__(self, url: str) -> None:
        self.request = FakeRequest(url)
        self.aborted = False
        self.continued = False

    def abort(self) -> None:
        self.aborted = True

    def continue_(self) -> None:
        self.continued = True


class FakePage:
    def __init__(self) -> None:
        self.handler = None

    def route(self, pattern: str, handler) -> None:
        self.handler = handler


class FakeContext:
    def __init__(self) -> None:
        self.handler = None
        self.listeners: dict[str, list] = {}

    def route(self, pattern: str, handler) -> None:
        self.handler = handler

    def on(self, event: str, cb) -> None:
        self.listeners.setdefault(event, []).append(cb)

    def emit_page(self, page: FakePage) -> None:
        for cb in self.listeners.get("page", []):
            cb(page)


def test_allows_in_scope_and_blocks_out_of_scope_with_redacted_log():
    ctx = FakeContext()
    blocked: list[str] = []
    attach_scope_route(ctx, {"app.example.com"}, blocked_log=blocked)

    r_ok = FakeRoute("https://app.example.com/api/me?token=secret123")
    ctx.handler(r_ok)
    assert r_ok.continued is True
    assert r_ok.aborted is False

    r_bad = FakeRoute("https://evil.example.org/steal?secret=abc")
    ctx.handler(r_bad)
    assert r_bad.aborted is True
    assert blocked == ["https://evil.example.org"]
    assert "secret=abc" not in blocked[0]


def test_blocks_unsupported_schemes_and_empty_allowlist():
    ctx = FakeContext()
    attach_scope_route(ctx, {"app.example.com"})

    for bad_url in ("javascript:alert(1)", "data:text/html,hi", "file:///etc/passwd", "ws://app.example.com/ws"):
        r = FakeRoute(bad_url)
        ctx.handler(r)
        assert r.aborted is True

    empty_ctx = FakeContext()
    attach_scope_route(empty_ctx, set())
    r_any = FakeRoute("https://app.example.com/")
    empty_ctx.handler(r_any)
    assert r_any.aborted is True


def test_popup_page_inherits_scope_route():
    ctx = FakeContext()
    attach_scope_route(ctx, {"app.example.com"})
    popup = FakePage()
    ctx.emit_page(popup)

    assert popup.handler is not None
    r_bad = FakeRoute("https://evil.example.org/")
    popup.handler(r_bad)
    assert r_bad.aborted is True


def test_unlisted_target_produces_zero_browser_launches(monkeypatch, tmp_path):
    import socket
    from unittest.mock import MagicMock
    from tools.browser.agent import BrowserAgent

    monkeypatch.chdir(tmp_path)
    (tmp_path / "scope.yaml").write_text("allowed_hosts:\n  - api.example.com\n", encoding="utf-8")
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, family=0, type=0, proto=0, flags=0: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port or 443))
        ],
    )
    mock_pw = MagicMock()
    monkeypatch.setattr("playwright.sync_api.sync_playwright", mock_pw)

    agent = BrowserAgent()
    result = agent.run("https://unlisted.example.org")
    assert mock_pw.call_count == 0
    assert result == []


def test_listed_host_resolving_to_loopback_is_aborted(monkeypatch):
    import socket

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, family=0, type=0, proto=0, flags=0: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port or 443))
        ],
    )
    ctx = FakeContext()
    blocked: list[str] = []
    attach_scope_route(ctx, {"api.example.com"}, blocked_log=blocked)

    r = FakeRoute("https://api.example.com/admin?token=secret123")
    ctx.handler(r)
    assert r.aborted is True
    assert r.continued is False
    assert blocked == ["https://api.example.com"]


def test_listed_host_resolving_to_public_ip_continues(monkeypatch):
    import socket

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, family=0, type=0, proto=0, flags=0: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port or 443))
        ],
    )
    ctx = FakeContext()
    blocked: list[str] = []
    attach_scope_route(ctx, {"api.example.com"}, blocked_log=blocked)

    r = FakeRoute("https://api.example.com/health")
    ctx.handler(r)
    assert r.continued is True
    assert r.aborted is False
    assert blocked == []


def test_blocked_log_never_contains_query_string(monkeypatch):
    import socket

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, family=0, type=0, proto=0, flags=0: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port or 443))
        ],
    )
    ctx = FakeContext()
    blocked: list[str] = []
    attach_scope_route(ctx, {"api.example.com"}, blocked_log=blocked)

    r = FakeRoute("https://api.example.com/secret?api_key=supersecret&foo=bar")
    ctx.handler(r)
    assert r.aborted is True
    assert len(blocked) == 1
    assert "api_key" not in blocked[0]
    assert "supersecret" not in blocked[0]
    assert "?" not in blocked[0]
