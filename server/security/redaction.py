"""Deterministic credential redaction. No LLM is involved.
Applied before the model, the stream, storage, and logs."""

from __future__ import annotations

import os
import re
from typing import Any

# Environment variable name substrings whose exact values must never leave the server.
# Backward-compatible export; _known_values() dynamically scans all secret-like env vars.
KNOWN_SECRET_ENV_VARS = ("JWT_SECRET", "mongodb_url", "SECOPS_PASS_A", "SECOPS_PASS_B")
SECRET_ENV_KEYWORDS = (
    "KEY",
    "SECRET",
    "TOKEN",
    "PASS",
    "PASSWORD",
    "PRIVATE",
    "CREDENTIAL",
)
MIN_EXACT_LEN = 8

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
    ("db_uri", re.compile(r"(?:mongodb(?:\+srv)?|postgres(?:ql)?|mysql|redis)://[^\s'\"<>]+")),
    ("url_credentials", re.compile(r"https?://[^\s/:@'\"]+:[^\s/@'\"]+@[^\s'\"<>]+")),
    ("github_token", re.compile(r"\b(?:ghp|gho)_[A-Za-z0-9_]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
    ("stripe_live_key", re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b")),
    ("clerk_secret_key", re.compile(r"\bsk_(?:test|live)_[A-Za-z0-9]{10,}\b")),
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("sendgrid_key", re.compile(r"\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\b")),
    ("twilio_key", re.compile(r"\bSK[0-9a-fA-F]{32}\b")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")),
    ("session_cookie", re.compile(r"(?i)\b(?:__session|__clerk_db_jwt|sessionid|connect\.sid)=[^;\s]+")),
    ("env_assignment", re.compile(
        r"\b[A-Z0-9_]*(?:KEY|SECRET|TOKEN|PASS|PASSWORD|PRIVATE|CREDENTIAL)[A-Z0-9_]*\s*=\s*['\"]?[^\s'\"]{6,}['\"]?"
    )),
    ("credential_assignment", re.compile(
        r"(?i)\b(?:api[_-]?key|secret|token|password|passwd|pass|credential)\s*[:=]\s*['\"]?[^\s'\"]{6,}"
    )),
    ("high_entropy_credential", re.compile(
        r"(?i)\b(?:key|secret|token|password|credential|auth)\b[^\n]{0,32}\b([A-Za-z0-9+/=_-]{24,})\b"
    )),
]


def _is_secret_env_name(name: str) -> bool:
    upper = name.upper()
    return any(kw in upper for kw in SECRET_ENV_KEYWORDS)


def _has_embedded_credentials(value: str) -> bool:
    return bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://[^/\s:@]+:[^/\s@]+@", value))


def _known_values() -> list[str]:
    values = {
        val
        for name, val in os.environ.items()
        if val and (_is_secret_env_name(name) or _has_embedded_credentials(val))
    }
    return sorted((v for v in values if len(v) >= MIN_EXACT_LEN), key=len, reverse=True)


def contains_secret(text: str) -> bool:
    """Return True if text contains any known secret or credential pattern."""
    if not text:
        return False
    return redact_text(text) != text


def redact_text(text: str) -> str:
    if not text:
        return text
    for value in _known_values():
        text = text.replace(value, "[REDACTED:known_secret]")
    for label, pattern in PATTERNS:
        text = pattern.sub(f"[REDACTED:{label}]", text)
    return text


def redact_obj(obj: Any) -> Any:
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, dict):
        return {k: redact_obj(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact_obj(v) for v in obj]
    return obj


class StreamRedactor:
    """Redacts streamed text. Holds back the newest WINDOW characters so a secret
    split across tokens is matched whole before any part of it is emitted. An open
    PRIVATE KEY block is held until its END marker arrives."""

    WINDOW = 1024

    def __init__(self) -> None:
        self._held = ""

    def feed(self, token: str) -> str:
        self._held = redact_text(self._held + token)
        if self._open_private_key_block():
            return ""
        if len(self._held) <= self.WINDOW:
            return ""
        cut = len(self._held) - self.WINDOW
        out, self._held = self._held[:cut], self._held[cut:]
        return out

    def flush(self) -> str:
        out = "[REDACTED:private_key]" if self._open_private_key_block() else self._held
        self._held = ""
        return out

    def _open_private_key_block(self) -> bool:
        start = self._held.rfind("-----BEGIN")
        if start == -1:
            return False
        block = self._held[start:]
        return "PRIVATE KEY" in block and "-----END" not in block
