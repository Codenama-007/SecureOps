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
