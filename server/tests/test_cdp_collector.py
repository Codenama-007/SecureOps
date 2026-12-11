"""Tests for CDP Network script capture and allowed_hosts filtering."""

from __future__ import annotations

import hashlib
from typing import Any
from tools.frontend.collector import collect_cdp_scripts


class FakeDriver:
    """Fake Selenium WebDriver supporting execute_cdp_cmd and get_log('performance')."""

    def __init__(self, logs: list[dict[str, Any]], bodies: dict[str, dict[str, Any]]) -> None:
        self.cdp_calls: list[tuple[str, dict[str, Any]]] = []
        self._logs = logs
        self._bodies = bodies
        self.get_log_calls = 0

    def execute_cdp_cmd(self, cmd: str, params: dict[str, Any]) -> dict[str, Any]:
        self.cdp_calls.append((cmd, params))
        if cmd == "Network.getResponseBody":
            req_id = params["requestId"]
            if req_id not in self._bodies:
                raise RuntimeError("No body available")
            return self._bodies[req_id]
        return {}

    def get_log(self, log_type: str) -> list[dict[str, Any]]:
        self.get_log_calls += 1
        if log_type == "performance":
            logs = list(self._logs)
            self._logs.clear()
            return logs
        return []


def _perf_entry(method: str, params: dict[str, Any]) -> dict[str, Any]:
    import json

    return {"message": json.dumps({"message": {"method": method, "params": params}})}


def test_cdp_captures_lazy_script_skips_failed_body_and_filters_out_of_scope() -> None:
    lazy_js = "console.log('lazy');"
    logs = [
        _perf_entry(
            "Fetch.requestPaused",
            {"requestId": "fetch-1", "request": {"url": "https://example.com/lazy.js"}},
        ),
        _perf_entry(
            "Network.responseReceived",
            {
                "requestId": "req-1",
                "response": {
                    "url": "https://example.com/lazy.js",
                    "status": 200,
                    "mimeType": "application/javascript",
                },
            },
        ),
        _perf_entry(
            "Network.responseReceived",
            {
                "requestId": "req-evil",
                "response": {
                    "url": "https://evil.com/tracker.js",
                    "status": 200,
                    "mimeType": "application/javascript",
                },
            },
        ),
        _perf_entry(
            "Network.responseReceived",
            {
                "requestId": "req-2",
                "response": {
                    "url": "https://example.com/broken.mjs",
                    "status": 200,
                    "mimeType": "text/javascript",
                },
            },
        ),
    ]
    bodies = {
        "req-1": {"body": lazy_js, "base64Encoded": False},
        "req-evil": {"body": "evil()", "base64Encoded": False},
        # req-2 intentionally missing to simulate Network.getResponseBody failure
    }
    driver = FakeDriver(logs=logs, bodies=bodies)

    script_responses, script_bodies = collect_cdp_scripts(
        driver=driver,
        allowed_hosts={"example.com"},
        idle_timeout=0.05,
        max_wait=0.2,
    )

    assert len(script_responses) == 1
    meta = script_responses[0]
    assert meta["url"] == "https://example.com/lazy.js"
    assert meta["status"] == 200
    assert meta["size"] == len(lazy_js.encode("utf-8"))
    assert meta["body_sha256"] == hashlib.sha256(lazy_js.encode("utf-8")).hexdigest()
    assert script_bodies["https://example.com/lazy.js"] == lazy_js
    assert "https://evil.com/tracker.js" not in script_bodies

    fetch_cmds = [cmd for cmd, _ in driver.cdp_calls if cmd.startswith("Fetch.")]
    assert fetch_cmds == []


def test_cdp_collect_respects_max_iterations() -> None:
    """Continuous script activity must still exit when max_iterations is hit."""

    class StickyLogDriver:
        def __init__(self) -> None:
            self.get_log_calls = 0
            self.cdp_calls: list[tuple[str, dict[str, Any]]] = []

        def execute_cdp_cmd(self, cmd: str, params: dict[str, Any]) -> dict[str, Any]:
            self.cdp_calls.append((cmd, params))
            if cmd == "Network.getResponseBody":
                return {"body": "console.log(1);", "base64Encoded": False}
            return {}

        def get_log(self, log_type: str) -> list[dict[str, Any]]:
            self.get_log_calls += 1
            # Never go idle: each poll yields a new in-scope script response.
            return [
                _perf_entry(
                    "Network.responseReceived",
                    {
                        "requestId": f"req-{self.get_log_calls}",
                        "response": {
                            "url": f"https://example.com/app-{self.get_log_calls}.js",
                            "status": 200,
                            "mimeType": "application/javascript",
                        },
                    },
                )
            ]

    driver = StickyLogDriver()
    script_responses, script_bodies = collect_cdp_scripts(
        driver=driver,
        allowed_hosts={"example.com"},
        idle_timeout=60.0,
        max_wait=60.0,
        max_iterations=5,
    )

    assert driver.get_log_calls == 5
    assert len(script_responses) == 5
    assert len(script_bodies) == 5
