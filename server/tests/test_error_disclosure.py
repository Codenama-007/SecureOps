"""Offline tests for error-response disclosure check (Step 2.5)."""

import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.http_client import ScopedHttpClient
from tools.backend.blackbox import probe_error_handling


def _client_for(handler) -> ScopedHttpClient:
    return ScopedHttpClient(
        allowed_host="api.example.com",
        requests_per_second=0,
        transport=httpx.MockTransport(handler),
    )


def test_stack_trace_detected_and_secrets_redacted():
    secret = "my_super_secret_token_12345"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            500,
            text=f"Traceback (most recent call last):\n  File '/app/main.py'\napi_key={secret}",
        )

    with _client_for(handler) as client:
        findings = probe_error_handling(client, ["https://api.example.com/items"])

    assert len(findings) == 1
    assert secret not in findings[0].evidence
    assert "[REDACTED]" in findings[0].evidence


def test_generic_400_and_500_not_flagged():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": "Invalid query parameter"})

    with _client_for(handler) as client:
        assert probe_error_handling(client, ["https://api.example.com/items"]) == []

    def handler_500(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="Internal Server Error")

    with _client_for(handler_500) as client:
        assert probe_error_handling(client, ["https://api.example.com/items"]) == []


def test_response_size_limit_enforced():
    padding = "A" * 500
    body = padding + "Traceback (most recent call last):"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text=body)

    with _client_for(handler) as client:
        assert probe_error_handling(client, ["https://api.example.com/items"], max_bytes=100) == []
