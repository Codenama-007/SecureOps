"""Deterministic credential redaction. No LLM is involved.
Applied before the model, the stream, storage, and logs."""

from __future__ import annotations

import os
import re
from typing import Any

# Environment variables whose exact values must never leave the server.
KNOWN_SECRET_ENV_VARS = ("JWT_SECRET", "mongodb_url", "SECOPS_PASS_A", "SECOPS_PASS_B")
MIN_EXACT_LEN = 8

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
    ("db_uri", re.compile(r"(?:mongodb(?:\+srv)?|postgres(?:ql)?|mysql|redis)://[^\s'\"<>]+")),
    ("clerk_secret_key", re.compile(r"\bsk_(?:test|live)_[A-Za-z0-9]{10,}\b")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")),
    ("session_cookie", re.compile(r"(?i)\b(?:__session|__clerk_db_jwt|sessionid|connect\.sid)=[^;\s]+")),
    ("credential_assignment", re.compile(
        r"(?i)\b(?:api[_-]?key|secret|token|password|passwd|pass)\s*[:=]\s*['\"]?[^\s'\"]{6,}"
    )),
]


def _known_values() -> list[str]:
    values = {os.getenv(name, "") for name in KNOWN_SECRET_ENV_VARS}
    return sorted((v for v in values if len(v) >= MIN_EXACT_LEN), key=len, reverse=True)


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
