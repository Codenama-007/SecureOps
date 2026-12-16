"""OpenAPI schema analysis for backend security auditing (Step 2.2)."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import urljoin

from pydantic import BaseModel, Field

from core.http_client import ScopedHttpClient
from tools.frontend.models import Finding


DEFAULT_MAX_SCHEMA_BYTES = 1_048_576  # 1 MiB


class OpenApiAuditReport(BaseModel):
    """Structured summary of an OpenAPI schema audit."""

    schema_url: str
    operations_by_method: dict[str, int] = Field(default_factory=dict)
    skipped_operations: list[str] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)


def audit_openapi_schema(
    client: ScopedHttpClient,
    base_url: str,
    schema_path: str = "/openapi.json",
    approved_safe_get_paths: list[str] | None = None,
    max_bytes: int = DEFAULT_MAX_SCHEMA_BYTES,
) -> OpenApiAuditReport:
    """Fetch and defensively audit an OpenAPI schema through ScopedHttpClient."""
    schema_url = urljoin(base_url, schema_path)
    report = OpenApiAuditReport(schema_url=schema_url)

    resp = client.request("GET", schema_url)
    if len(resp.content) > max_bytes:
        report.findings.append(Finding(
            id="BE-OAPI-001",
            module="backend",
            category="A05:2021-Security Misconfiguration",
            severity="info",
            confidence="potential",
            location=schema_url,
            evidence=f"OpenAPI schema exceeded max size limit ({len(resp.content)} > {max_bytes} bytes).",
            description="OpenAPI schema response was truncated/skipped due to size limit.",
            remediation="Review schema size or configure an explicit limit.",
        ))
        return report

    if resp.status_code in (401, 403):
        return report

    content_type = resp.headers.get("content-type", "").lower()
    if "json" not in content_type and not resp.text.lstrip().startswith("{"):
        return report

    try:
        schema: Any = resp.json()
    except (json.JSONDecodeError, ValueError):
        report.findings.append(Finding(
            id="BE-OAPI-002",
            module="backend",
            category="A05:2021-Security Misconfiguration",
            severity="info",
            confidence="potential",
            location=schema_url,
            evidence="OpenAPI endpoint returned malformed JSON.",
            description="Unable to parse OpenAPI schema due to invalid JSON.",
            remediation="Ensure the OpenAPI endpoint serves valid JSON.",
        ))
        return report

    if not isinstance(schema, dict) or not isinstance(schema.get("paths"), dict):
        return report

    global_security = schema.get("security")
    has_global_security = isinstance(global_security, list) and len(global_security) > 0

    unauthenticated_ops: list[str] = []
    for path, path_item in schema["paths"].items():
        if not isinstance(path_item, dict):
            continue
        for method, op in path_item.items():
            m_upper = method.upper()
            if m_upper not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}:
                continue
            report.operations_by_method[m_upper] = report.operations_by_method.get(m_upper, 0) + 1

            if m_upper not in {"GET", "HEAD"}:
                report.skipped_operations.append(f"{m_upper} {path} (skipped: may change state)")

            if isinstance(op, dict):
                op_sec = op.get("security")
                if op_sec is None and not has_global_security:
                    unauthenticated_ops.append(f"{m_upper} {path}")
                elif isinstance(op_sec, list) and len(op_sec) == 0:
                    unauthenticated_ops.append(f"{m_upper} {path}")

    if unauthenticated_ops:
        sample = ", ".join(unauthenticated_ops[:10])
        report.findings.append(Finding(
            id="BE-OAPI-003",
            module="backend",
            category="A01:2021-Broken Access Control",
            severity="low",
            confidence="potential",
            location=schema_url,
            evidence=f"Operations without declared security requirements: {sample}.",
            description="OpenAPI schema declares operations without explicit authentication/security requirements.",
            remediation="Define global or per-operation security schemes in the OpenAPI specification.",
            references=["https://swagger.io/docs/specification/authentication/"],
        ))

    # Optionally probe only explicitly approved safe GET endpoints
    for safe_path in (approved_safe_get_paths or []):
        target_url = urljoin(base_url, safe_path)
        probe_resp = client.request("GET", target_url)
        if 200 <= probe_resp.status_code < 300:
            ct = probe_resp.headers.get("content-type", "").lower()
            if "json" in ct:
                try:
                    body = probe_resp.json()
                except (json.JSONDecodeError, ValueError):
                    body = None
                if isinstance(body, (dict, list)):
                    report.findings.append(Finding(
                        id="BE-OAPI-004",
                        module="backend",
                        category="A01:2021-Broken Access Control",
                        severity="info",
                        confidence="potential",
                        location=target_url,
                        evidence=f"Approved GET endpoint returned HTTP {probe_resp.status_code} JSON response anonymously.",
                        description="Anonymous GET request to approved endpoint succeeded with JSON payload; verify intended access policy.",
                        remediation="Confirm whether this endpoint is intended to be publicly accessible.",
                    ))

    return report
