"""Client-side endpoint and route candidate extractor.

Discovers candidate endpoints from collected, in-scope JavaScript bundles and
Next.js route manifests. Discovered endpoints are candidates only—never
authorization and never confirmed vulnerabilities.
"""

from __future__ import annotations

import json
import re
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

from pydantic import BaseModel, Field

from core.http_client import ScopeViolationError


_SENSITIVE_QUERY_KEYS = frozenset({
    "token",
    "access_token",
    "auth",
    "key",
    "api_key",
    "apikey",
    "secret",
    "password",
    "passwd",
    "session",
    "sid",
    "jwt",
    "code",
})

# Regex patterns for static JS endpoint extraction (fallback when no JS AST parser is installed).
# Limitations: may miss dynamically constructed URLs (e.g. template literals with variables,
# string concatenation across statements) and may match string literals in comments.
_ENDPOINT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("fetch", re.compile(r"""fetch\s*\(\s*['"`]([^'"`\s]+)['"`]""")),
    ("xhr", re.compile(r"""\.open\s*\(\s*['"`](?:GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)['"`]\s*,\s*['"`]([^'"`\s]+)['"`]""", re.IGNORECASE)),
    ("axios_or_client", re.compile(r"""(?:axios|http|api|client)\s*\.\s*(?:get|post|put|patch|delete|request)\s*\(\s*['"`]([^'"`\s]+)['"`]""", re.IGNORECASE)),
    ("graphql", re.compile(r"""['"`]([^'"`\s]*graphql[^'"`\s]*)['"`]""", re.IGNORECASE)),
    ("rest_api_path", re.compile(r"""['"`](/(?:api|v[0-9]+)/[^'"`\s]*)['"`]""")),
    ("api_base_url", re.compile(r"""(?:baseURL|apiUrl|API_URL|apiBase)\s*[:=]\s*['"`](https?://[^'"`\s]+|/[^'"`\s]*)['"`]""", re.IGNORECASE)),
]


class EndpointCandidate(BaseModel):
    """A normalized, deduplicated endpoint candidate discovered in client-side code."""

    kind: str = Field(default="endpoint_candidate", frozen=True)
    url: str
    path: str
    source_bundle: str
    line: int | None = None
    offset: int | None = None
    discovery_method: str
    in_scope: bool


def _redact_query(query: str) -> str:
    """Redact sensitive query parameter values while preserving parameter names."""
    if not query:
        return ""
    pairs = parse_qsl(query, keep_blank_values=True)
    redacted = [
        (k, "[REDACTED]" if k.lower() in _SENSITIVE_QUERY_KEYS else v)
        for k, v in pairs
    ]
    return urlencode(redacted)


def _normalize_url(raw_url: str, base_url: str, allowed_host: str) -> tuple[str, str, bool] | None:
    """Normalize a raw URL against base_url, redact sensitive query values, and check scope.

    Returns (normalized_url, path, in_scope) or None if the URL is malformed or non-HTTP(S).
    """
    raw_url = raw_url.strip()
    if not raw_url or any(ch.isspace() for ch in raw_url):
        return None
    if raw_url.startswith(("javascript:", "data:", "mailto:", "tel:", "#")):
        return None

    try:
        joined = urljoin(base_url, raw_url)
        parsed = urlparse(joined)
    except ValueError:
        return None

    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None

    redacted_query = _redact_query(parsed.query)
    normalized = urlunparse((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        parsed.path or "/",
        "",
        redacted_query,
        "",
    ))
    in_scope = parsed.netloc.lower() == allowed_host.lower()
    return normalized, (parsed.path or "/"), in_scope


def _line_and_offset(text: str, pos: int) -> tuple[int, int]:
    """Return 1-based line number and 0-based character offset for a match position."""
    line = text.count("\n", 0, pos) + 1
    last_nl = text.rfind("\n", 0, pos)
    offset = pos if last_nl == -1 else pos - last_nl - 1
    return line, offset


def _extract_nextjs_manifest_routes(text: str) -> list[tuple[str, int]]:
    """Extract route paths from Next.js build manifest JSON if present."""
    routes: list[tuple[str, int]] = []
    stripped = text.strip()
    if not stripped.startswith("{"):
        return routes
    try:
        data = json.loads(stripped)
    except (json.JSONDecodeError, ValueError):
        return routes

    if not isinstance(data, dict):
        return routes

    # Next.js _buildManifest.js / routes-manifest.json style keys
    for key in ("sortedPages", "pages", "dynamicRoutes", "staticRoutes"):
        val = data.get(key)
        if isinstance(val, list):
            for item in val:
                if isinstance(item, str) and item.startswith("/"):
                    routes.append((item, 0))
                elif isinstance(item, dict) and isinstance(item.get("page"), str):
                    routes.append((item["page"], 0))
        elif isinstance(val, dict):
            for route_key in val.keys():
                if isinstance(route_key, str) and route_key.startswith("/"):
                    routes.append((route_key, 0))
    return routes


def extract_endpoints_from_scripts(
    scripts: dict[str, str],
    base_url: str,
    allowed_host: str,
) -> list[EndpointCandidate]:
    """Extract, normalize, and deduplicate candidate endpoints from JS bundles and manifests."""
    candidates: list[EndpointCandidate] = []
    seen_urls: set[str] = set()

    for bundle_name, content in scripts.items():
        if not content:
            continue

        # 1. Next.js manifest routes
        for route_path, pos in _extract_nextjs_manifest_routes(content):
            norm = _normalize_url(route_path, base_url, allowed_host)
            if norm is None:
                continue
            norm_url, path, in_scope = norm
            if norm_url not in seen_urls:
                seen_urls.add(norm_url)
                candidates.append(EndpointCandidate(
                    url=norm_url,
                    path=path,
                    source_bundle=bundle_name,
                    line=1,
                    offset=pos,
                    discovery_method="nextjs_manifest",
                    in_scope=in_scope,
                ))

        # 2. Regex-based JS endpoint patterns
        for method_name, pattern in _ENDPOINT_PATTERNS:
            for match in pattern.finditer(content):
                raw_target = match.group(1)
                norm = _normalize_url(raw_target, base_url, allowed_host)
                if norm is None:
                    continue
                norm_url, path, in_scope = norm
                if norm_url not in seen_urls:
                    seen_urls.add(norm_url)
                    line, offset = _line_and_offset(content, match.start(1))
                    candidates.append(EndpointCandidate(
                        url=norm_url,
                        path=path,
                        source_bundle=bundle_name,
                        line=line,
                        offset=offset,
                        discovery_method=method_name,
                        in_scope=in_scope,
                    ))

    return candidates


def revalidate_endpoint_scope(candidate: EndpointCandidate, allowed_host: str) -> EndpointCandidate:
    """Revalidate an EndpointCandidate against allowed_host immediately before any execution.

    Raises ScopeViolationError if the candidate's host does not match allowed_host.
    """
    host = urlparse(candidate.url).netloc.lower()
    if host != allowed_host.lower():
        raise ScopeViolationError(
            f"Endpoint candidate '{candidate.url}' is out of scope (allowed: '{allowed_host}')"
        )
    return candidate
