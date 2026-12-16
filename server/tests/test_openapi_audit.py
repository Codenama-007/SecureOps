"""Offline tests for OpenAPI schema analysis (Step 2.2)."""

import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.http_client import ScopeViolationError, ScopedHttpClient
from tools.backend.openapi_audit import audit_openapi_schema


def _client_for(handler) -> ScopedHttpClient:
    return ScopedHttpClient(
        allowed_host="api.example.com",
        requests_per_second=0,
        transport=httpx.MockTransport(handler),
    )


def test_public_openapi_with_missing_security_and_skipped_mutations():
    schema = {
        "openapi": "3.0.0",
        "paths": {
            "/users": {
                "get": {"summary": "List users"},
                "post": {"summary": "Create user"},
            }
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=schema)

    with _client_for(handler) as client:
        report = audit_openapi_schema(client, "https://api.example.com")

    assert report.operations_by_method == {"GET": 1, "POST": 1}
    assert any("POST /users" in s for s in report.skipped_operations)
    assert any(f.id == "BE-OAPI-003" and f.confidence == "potential" for f in report.findings)


def test_declared_global_security_produces_no_missing_auth_finding():
    schema = {
        "openapi": "3.0.0",
        "security": [{"bearerAuth": []}],
        "paths": {"/items": {"get": {"summary": "Items"}}},
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=schema)

    with _client_for(handler) as client:
        report = audit_openapi_schema(client, "https://api.example.com")

    assert report.findings == []


def test_401_or_non_json_schema_returns_empty_findings():
    def handler_401(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="Unauthorized")

    with _client_for(handler_401) as client:
        assert audit_openapi_schema(client, "https://api.example.com").findings == []

    def handler_html(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>Not JSON</html>", headers={"content-type": "text/html"})

    with _client_for(handler_html) as client:
        assert audit_openapi_schema(client, "https://api.example.com").findings == []


def test_malformed_json_schema_handled_safely():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="{bad json", headers={"content-type": "application/json"})

    with _client_for(handler) as client:
        report = audit_openapi_schema(client, "https://api.example.com")

    assert len(report.findings) == 1
    assert report.findings[0].id == "BE-OAPI-002"


def test_out_of_scope_schema_url_raises_scope_violation():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={})

    with _client_for(handler) as client:
        with pytest.raises(ScopeViolationError):
            audit_openapi_schema(client, "https://evil.example.org")


def test_approved_safe_get_endpoint_json_response():
    schema = {"openapi": "3.0.0", "security": [{"bearerAuth": []}], "paths": {"/health": {"get": {}}}}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/openapi.json":
            return httpx.Response(200, json=schema)
        return httpx.Response(200, json={"status": "ok"})

    with _client_for(handler) as client:
        report = audit_openapi_schema(
            client,
            "https://api.example.com",
            approved_safe_get_paths=["/health"],
        )

    assert any(f.id == "BE-OAPI-004" for f in report.findings)
