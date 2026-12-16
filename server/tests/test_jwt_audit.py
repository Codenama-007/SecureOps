"""Offline tests for passive JWT analyzer (Step 2.3)."""

import base64
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.backend.jwt_audit import audit_jwt_token


def _make_jwt(header: dict, payload: dict, sig: str = "fakesig") -> str:
    def _enc(obj: dict) -> str:
        raw = json.dumps(obj, separators=(",", ":")).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    return f"{_enc(header)}.{_enc(payload)}.{sig}"


def test_valid_jwt_with_all_claims_produces_no_findings():
    tok = _make_jwt(
        {"alg": "RS256", "typ": "JWT"},
        {"sub": "123", "iss": "https://auth.example.com", "aud": "api", "exp": int(time.time()) + 3600},
    )
    assert audit_jwt_token(tok) == []


def test_malformed_token_handled_safely_without_leaking_raw_token():
    raw = "not.a.valid.jwt.token"
    findings = audit_jwt_token(raw)
    assert len(findings) == 1
    assert findings[0].id == "BE-JWT-001"
    assert raw not in findings[0].evidence


def test_alg_none_and_unsupported_alg_flagged_as_potential():
    tok_none = _make_jwt({"alg": "none"}, {"iss": "a", "aud": "b", "exp": int(time.time()) + 60})
    f_none = audit_jwt_token(tok_none)
    assert any(f.id == "BE-JWT-003" and f.confidence == "potential" for f in f_none)

    tok_unk = _make_jwt({"alg": "ROT13"}, {"iss": "a", "aud": "b", "exp": int(time.time()) + 60})
    f_unk = audit_jwt_token(tok_unk)
    assert any(f.id == "BE-JWT-004" for f in f_unk)


def test_sensitive_claims_redacted_and_raw_token_never_in_findings():
    secret_val = "super_secret_password_999"
    tok = _make_jwt(
        {"alg": "HS256"},
        {"sub": "u1", "password": secret_val},
    )
    findings = audit_jwt_token(tok)
    serialized = json.dumps([f.model_dump() for f in findings])
    assert secret_val not in serialized
    assert tok not in serialized
    assert any(f.id == "BE-JWT-007" and "[REDACTED]" in f.evidence for f in findings)
    assert any(f.id == "BE-JWT-005" for f in findings)
