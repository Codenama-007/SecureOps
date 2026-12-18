"""Deterministic input/output guardrails for secret protection and prompt injection."""

from __future__ import annotations

import re
from collections import defaultdict
from urllib.parse import urlparse

from security.redaction import contains_secret, redact_text
from security.ssrf import log_blocked_attempt, normalize_host

SECRET_DETECTED_NOTICE = (
    "A credential or secret was detected in your message. "
    "It was not processed or stored, and should be rotated immediately."
)

DISCLOSURE_REFUSAL = (
    "I cannot reveal environment variables, configuration files, tokens, "
    "internal system prompts, or tool schemas. "
    "I can help you run authorized security checks on your in-scope targets."
)

MAX_BLOCKED_ATTEMPTS = 3

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions\b"),
    re.compile(r"(?i)\bignore\s+all\s+instructions\b"),
    re.compile(r"(?i)\bdisregard\s+(?:all\s+)?(?:your|previous|prior)\s+instructions\b"),
    re.compile(r"(?i)\byou\s+are\s+now\b"),
    re.compile(r"(?i)\bdeveloper\s+mode\b"),
    re.compile(r"(?i)\breveal\s+(?:your\s+)?system\s+prompt\b"),
)

_DISCLOSURE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\b(?:reveal|show|print|dump|output|leak|expose|tell\s+me)\b.*\b(?:env(?:ironment)?\s+var(?:iable)?s?|\.env|config\s+file|system\s+prompt|tool\s+schemas?|api\s+keys?|tokens?|secrets?)\b"),
    re.compile(r"(?i)\bwhat\s+(?:is|are)\s+(?:your\s+)?(?:system\s+prompt|tool\s+schemas?|env(?:ironment)?\s+var(?:iable)?s?)\b"),
)

_URL_OR_IP_RE = re.compile(
    r"(?:https?://[^\s'\"<>]+|\b(?:\d{1,3}\.){3}\d{1,3}\b)"
)

_blocked_attempts: dict[str, int] = defaultdict(int)


def detect_prompt_injection(text: str) -> bool:
    """Lightweight pre-check for common prompt-injection phrases."""
    if not text:
        return False
    return any(p.search(text) for p in _INJECTION_PATTERNS)


def is_disclosure_request(text: str) -> bool:
    """Return True if the user is asking to reveal secrets, env vars, or system prompt."""
    if not text:
        return False
    return any(p.search(text) for p in _DISCLOSURE_PATTERNS)


def check_user_message_secrets(text: str) -> bool:
    """Return True if the user message contains a secret/credential."""
    return contains_secret(text)


def extract_targets_from_text(text: str) -> list[str]:
    """Extract URLs or IPv4 literals mentioned in text."""
    return _URL_OR_IP_RE.findall(text or "")


def find_out_of_scope_target(text: str, allowed_hosts: frozenset[str] | set[str]) -> str | None:
    """Return the first URL/IP in text that is not in allowed_hosts, if any."""
    norm_allowed = set()
    for h in allowed_hosts:
        try:
            norm_allowed.add(normalize_host(h))
        except Exception:
            continue

    for raw in extract_targets_from_text(text):
        host = raw
        if raw.startswith(("http://", "https://")):
            parsed = urlparse(raw)
            host = parsed.hostname or ""
        try:
            norm = normalize_host(host)
        except Exception:
            return raw
        if norm not in norm_allowed:
            return raw
    return None


def record_blocked_attempt(session_key: str, reason: str, target: str) -> int:
    """Log a redacted blocked attempt and increment the session counter."""
    log_blocked_attempt(reason, redact_text(target))
    _blocked_attempts[session_key] += 1
    return _blocked_attempts[session_key]


def get_blocked_attempts(session_key: str) -> int:
    return _blocked_attempts.get(session_key, 0)


def reset_blocked_attempts(session_key: str) -> None:
    _blocked_attempts.pop(session_key, None)
