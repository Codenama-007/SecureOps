"""Tests for Step 1: CDP script capture and Fetch scope blocking."""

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

    def execute_cdp_cmd(self, cmd: str, params: dict[str, Any]) -> dict[str, Any]:
        self.cdp_calls.append((cmd, params))
        if cmd == "Network.getResponseBody":
            req_id = params["requestId"]
            if req_id not in self._bodies:
                raise RuntimeError("No body available")
            return self._bodies[req_id]
        return {}

    def get_log(self, log_type: str) -> list[dict[str, Any]]:
        if log_type == "performance":
            logs = list(self._logs)
            self._logs.clear()
            return logs
        return []


def _perf_entry(method: str, params: dict[str, Any]) -> dict[str, Any]:
    import json

    return {"message": json.dumps({"message": {"method": method, "params": params}})}


def test_cdp_captures_lazy_script_skips_failed_body_and_blocks_out_of_scope() -> None:
    lazy_js = "console.log('lazy');"
    logs = [
        _perf_entry(
            "Fetch.requestPaused",
            {"requestId": "fetch-1", "request": {"url": "https://example.com/lazy.js"}},
        ),
        _perf_entry(
            "Fetch.requestPaused",
            {"requestId": "fetch-2", "request": {"url": "https://evil.com/tracker.js"}},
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

    assert ("Fetch.continueRequest", {"requestId": "fetch-1"}) in driver.cdp_calls
    assert ("Fetch.failRequest", {"requestId": "fetch-2", "errorReason": "BlockedByClient"}) in driver.cdp_calls
