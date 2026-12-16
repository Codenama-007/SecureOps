"""Offline tests for client-side endpoint and route extractor (Step 1.2)."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.http_client import ScopeViolationError
from tools.frontend.endpoints import (
    EndpointCandidate,
    extract_endpoints_from_scripts,
    revalidate_endpoint_scope,
)


def test_extracts_relative_and_absolute_in_scope_endpoints():
    scripts = {
        "app.js": """
        const res = await fetch('/api/v1/users?token=secret123&page=2');
        const gq = "https://example.com/graphql";
        xhr.open('POST', '/api/v1/orders');
        """,
    }
    candidates = extract_endpoints_from_scripts(
        scripts,
        base_url="https://example.com/app/",
        allowed_host="example.com",
    )
    urls = {c.url: c for c in candidates}
    assert "https://example.com/api/v1/users?token=%5BREDACTED%5D&page=2" in urls
    assert "https://example.com/graphql" in urls
    assert "https://example.com/api/v1/orders" in urls
    assert all(c.kind == "endpoint_candidate" for c in candidates)
    assert all(c.in_scope is True for c in candidates)
    assert urls["https://example.com/graphql"].source_bundle == "app.js"
    assert urls["https://example.com/graphql"].line is not None


def test_marks_out_of_scope_and_revalidation_blocks():
    scripts = {
        "bundle.js": "fetch('https://evil.example.org/api/steal');",
    }
    candidates = extract_endpoints_from_scripts(
        scripts,
        base_url="https://example.com",
        allowed_host="example.com",
    )
    assert len(candidates) == 1
    assert candidates[0].in_scope is False
    with pytest.raises(ScopeViolationError):
        revalidate_endpoint_scope(candidates[0], "example.com")


def test_deduplicates_and_ignores_malformed_urls():
    scripts = {
        "a.js": """
        fetch('/api/items');
        fetch('https://example.com/api/items');
        fetch('javascript:alert(1)');
        fetch('   ');
        fetch('https://[invalid-ipv6');
        """,
    }
    candidates = extract_endpoints_from_scripts(
        scripts,
        base_url="https://example.com",
        allowed_host="example.com",
    )
    assert len(candidates) == 1
    assert candidates[0].path == "/api/items"


def test_parses_nextjs_route_manifest():
    manifest = json.dumps({
        "sortedPages": ["/", "/dashboard", "/api/auth/session"],
    })
    candidates = extract_endpoints_from_scripts(
        {"_buildManifest.json": manifest},
        base_url="https://example.com",
        allowed_host="example.com",
    )
    paths = {c.path for c in candidates}
    assert "/" in paths
    assert "/dashboard" in paths
    assert "/api/auth/session" in paths
    assert all(c.discovery_method == "nextjs_manifest" for c in candidates)
