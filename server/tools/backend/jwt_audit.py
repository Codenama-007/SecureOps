"""Passive JWT analyzer for inspecting token metadata without key recovery (Step 2.3)."""

from __future__ import annotations

import base64
import json
import time
from typing import Any

from tools.frontend.models import Finding


_SENSITIVE_CLAIM_KEYS = frozenset({
    "password",
    "passwd",
    "secret",
    "token",
    "access_token",
    "refresh_token",
    "api_key",
    "apikey",
    "ssn",
    "private_key",
})
_SUPPORTED_ALGS = frozenset({
    "HS256", "HS384", "HS512",
    "RS256", "RS384", "RS512",
    "ES256", "ES384", "ES512",
    "PS256", "PS384", "PS512",
    "EdDSA",
})


def _b64url_decode_json(segment: str) -> dict[str, Any] | None:
    """Decode a base64url JWT segment into a JSON dict without trusting its contents."""
    if not segment:
        return None
    padding = "=" * (-len(segment) % 4)
    try:
        raw = base64.urlsafe_b64decode(segment + padding)
        obj = json.loads(raw.decode("utf-8"))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def audit_jwt_token(token: str, location: str = "provided-token") -> list[Finding]:
    """Passively inspect a JWT header and payload without persisting or logging the raw token."""
    findings: list[Finding] = []
    parts = token.strip().split(".")
    if len(parts) != 3:
        findings.append(Finding(
            id="BE-JWT-001",
            module="backend",
            category="A07:2021-Identification and Authentication Failures",
            severity="info",
            confidence="potential",
            location=location,
            evidence="Malformed JWT structure (expected 3 dot-separated segments).",
            description="Provided token does not conform to standard JWS 3-segment structure.",
            remediation="Verify token format and issuance.",
        ))
        return findings

    header = _b64url_decode_json(parts[0])
    payload = _b64url_decode_json(parts[1])
    if header is None or payload is None:
        findings.append(Finding(
            id="BE-JWT-002",
            module="backend",
            category="A07:2021-Identification and Authentication Failures",
            severity="info",
            confidence="potential",
            location=location,
            evidence="Unable to decode JWT header or payload as valid JSON.",
            description="Malformed JWT encoding prevented passive inspection.",
            remediation="Verify token encoding.",
        ))
        return findings

    alg = str(header.get("alg", ""))
    if alg.lower() == "none":
        findings.append(Finding(
            id="BE-JWT-003",
            module="backend",
            category="A02:2021-Cryptographic Failures",
            severity="medium",
            confidence="potential",
            location=location,
            evidence="JWT header specifies alg='none'.",
            description="Token header uses 'none' algorithm; server-side acceptance was not actively tested.",
            remediation="Reject unsigned ('none') JWTs on the server and enforce an explicit algorithm allowlist.",
            references=["https://owasp.org/Top10/A02_2021-Cryptographic_Failures/"],
        ))
    elif alg not in _SUPPORTED_ALGS:
        findings.append(Finding(
            id="BE-JWT-004",
            module="backend",
            category="A02:2021-Cryptographic Failures",
            severity="low",
            confidence="potential",
            location=location,
            evidence=f"JWT header specifies unsupported or unrecognized algorithm '{alg}'.",
            description="Token uses an unrecognized signing algorithm.",
            remediation="Use standard strong algorithms (e.g., RS256, ES256, EdDSA).",
        ))

    missing_claims = [c for c in ("exp", "iss", "aud") if c not in payload]
    if missing_claims:
        findings.append(Finding(
            id="BE-JWT-005",
            module="backend",
            category="A07:2021-Identification and Authentication Failures",
            severity="info",
            confidence="potential",
            location=location,
            evidence=f"JWT payload is missing standard claims: {', '.join(missing_claims)}.",
            description="Missing standard JWT claims (exp/iss/aud) may weaken token lifecycle or audience validation.",
            remediation="Include and validate exp, iss, and aud claims where appropriate.",
        ))

    exp = payload.get("exp")
    if isinstance(exp, (int, float)) and exp < time.time():
        findings.append(Finding(
            id="BE-JWT-006",
            module="backend",
            category="A07:2021-Identification and Authentication Failures",
            severity="info",
            confidence="potential",
            location=location,
            evidence="JWT 'exp' claim is in the past (token is expired).",
            description="Provided JWT has an expired 'exp' timestamp.",
            remediation="Ensure expired tokens are rejected by the server.",
        ))

    sensitive_found = [k for k in payload.keys() if str(k).lower() in _SENSITIVE_CLAIM_KEYS]
    if sensitive_found:
        redacted_list = ", ".join(f"{k}=[REDACTED]" for k in sorted(sensitive_found))
        findings.append(Finding(
            id="BE-JWT-007",
            module="backend",
            category="A02:2021-Cryptographic Failures",
            severity="medium",
            confidence="potential",
            location=location,
            evidence=f"JWT payload contains potentially sensitive claim(s): {redacted_list}.",
            description="JWTs are base64url-encoded (not encrypted by default); sensitive claims can be read by any holder.",
            remediation="Remove sensitive secrets/credentials from JWT payloads or use JWE.",
        ))

    return findings
