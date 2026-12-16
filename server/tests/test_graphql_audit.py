"""Offline tests for GraphQL introspection check (Step 2.4)."""

import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.http_client import ScopeViolationError, ScopedHttpClient
from tools.backend.graphql_audit import audit_graphql_endpoints


def _client_for(handler) -> ScopedHttpClient:
    return ScopedHttpClient(
        allowed_host="api.example.com",
        requests_per_second=0,
        transport=httpx.MockTransport(handler),
    )


def test_enabled_introspection_reported_with_minimal_evidence():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": {"__schema": {"queryType": {"name": "Query"}}}})

    with _client_for(handler) as client:
        report = audit_graphql_endpoints(client, ["https://api.example.com/graphql"])

    assert len(report.findings) == 1
    assert report.findings[0].severity == "low"
    assert "queryType.name=Query" in report.findings[0].evidence


def test_disabled_introspection_produces_no_findings():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"errors": [{"message": "Introspection is disabled"}]})

    with _client_for(handler) as client:
        report = audit_graphql_endpoints(client, ["https://api.example.com/graphql"])

    assert report.findings == []


def test_post_only_405_is_skipped_and_recorded():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(405, text="Method Not Allowed")

    with _client_for(handler) as client:
        report = audit_graphql_endpoints(client, ["https://api.example.com/graphql"])

    assert report.findings == []
    assert len(report.skipped) == 1
    assert "POST-only" in report.skipped[0]


def test_malformed_json_and_out_of_scope_handled():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="{not json")

    with _client_for(handler) as client:
        report = audit_graphql_endpoints(client, ["https://api.example.com/graphql"])
        assert report.findings == []

        with pytest.raises(ScopeViolationError):
            audit_graphql_endpoints(client, ["https://evil.example.org/graphql"])
