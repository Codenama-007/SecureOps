"""Read-only GraphQL introspection check (Step 2.4)."""

from __future__ import annotations

import json
from urllib.parse import urlencode, urlparse, urlunparse

from pydantic import BaseModel, Field

from core.http_client import ScopedHttpClient
from tools.frontend.models import Finding


_INTROSPECTION_QUERY = "{__schema{queryType{name}}}"


class GraphQLAuditReport(BaseModel):
    """Result of read-only GraphQL introspection checks."""

    findings: list[Finding] = Field(default_factory=list)
    skipped: list[str] = Field(default_factory=list)


def _with_introspection_query(url: str) -> str:
    parsed = urlparse(url)
    query = urlencode({"query": _INTROSPECTION_QUERY})
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", query, ""))


def audit_graphql_endpoints(
    client: ScopedHttpClient,
    endpoints: list[str],
) -> GraphQLAuditReport:
    """Perform a read-only GET introspection check on in-scope GraphQL endpoints."""
    report = GraphQLAuditReport()

    for idx, endpoint in enumerate(endpoints, start=1):
        target = _with_introspection_query(endpoint)
        resp = client.request("GET", target)

        if resp.status_code == 405 or (
            resp.status_code == 400 and "post" in resp.text.lower()
        ):
            report.skipped.append(
                f"{endpoint} (skipped: POST-only endpoint under GET/HEAD-only policy)"
            )
            continue

        if resp.status_code != 200:
            continue

        try:
            payload = resp.json()
        except (json.JSONDecodeError, ValueError):
            continue

        if not isinstance(payload, dict):
            continue

        data = payload.get("data")
        if isinstance(data, dict) and isinstance(data.get("__schema"), dict):
            qtype = data["__schema"].get("queryType") or {}
            qname = qtype.get("name", "unknown") if isinstance(qtype, dict) else "unknown"
            report.findings.append(Finding(
                id=f"BE-GQL-{idx:03d}",
                module="backend",
                category="A05:2021-Security Misconfiguration",
                severity="low",
                confidence="likely",
                location=endpoint,
                evidence=f"GraphQL GET introspection enabled (queryType.name={qname}).",
                description="GraphQL introspection is enabled via GET, exposing API schema metadata.",
                remediation="Disable GraphQL introspection in production environments.",
                references=["https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html"],
            ))

    return report
