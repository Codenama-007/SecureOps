"""Offline tests for dynamic API capture (Step 3.5)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.browser.api_capture import attach_api_capture


class FakeRequest:
    def __init__(self, url: str, method: str = "GET", resource_type: str = "fetch") -> None:
        self.url = url
        self.method = method
        self.resource_type = resource_type


class FakeResponse:
    def __init__(self, url: str, status: int = 200, method: str = "GET", resource_type: str = "fetch", content_type: str = "application/json") -> None:
        self.url = url
        self.status = status
        self.request = FakeRequest(url, method=method, resource_type=resource_type)
        self.headers = {"content-type": content_type}


class FakePage:
    def __init__(self) -> None:
        self._listeners: dict[str, list] = {}

    def on(self, event: str, cb) -> None:
        self._listeners.setdefault(event, []).append(cb)

    def emit_response(self, resp: FakeResponse) -> None:
        for cb in self._listeners.get("response", []):
            cb(resp)


def test_captures_xhr_fetch_redacts_secrets_and_deduplicates():
    page = FakePage()
    events = attach_api_capture(page, {"api.example.com"})

    page.emit_response(FakeResponse("https://api.example.com/v1/users?token=secret123&page=1", 200, "GET", "fetch"))
    page.emit_response(FakeResponse("https://api.example.com/v1/users?token=secret123&page=1", 200, "GET", "fetch"))
    page.emit_response(FakeResponse("https://api.example.com/logo.png", 200, "GET", "image", "image/png"))
    page.emit_response(FakeResponse("https://evil.example.org/api/steal", 200, "GET", "xhr"))

    assert len(events) == 1
    assert events[0].kind == "endpoint_candidate"
    assert "secret123" not in events[0].url
    assert "%5BREDACTED%5D" in events[0].url
