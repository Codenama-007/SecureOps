"""Dynamic XHR/Fetch API metadata capture for Playwright pages (Step 3.5)."""

from __future__ import annotations

from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from pydantic import BaseModel, Field


_SENSITIVE_KEYS = frozenset({
    "token", "access_token", "auth", "key", "api_key", "apikey",
    "secret", "password", "passwd", "session", "sid", "jwt", "code",
})


class CapturedApiEvent(BaseModel):
    """Deduplicated, redacted metadata for a captured XHR/Fetch response."""

    kind: str = Field(default="endpoint_candidate", frozen=True)
    url: str
    method: str
    status: int
    resource_type: str
    content_type: str = ""


def _redact_url(raw_url: str) -> str:
    parsed = urlparse(raw_url)
    if not parsed.query:
        return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path or "/", "", "", ""))
    pairs = parse_qsl(parsed.query, keep_blank_values=True)
    redacted = [(k, "[REDACTED]" if k.lower() in _SENSITIVE_KEYS else v) for k, v in pairs]
    return urlunparse((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        parsed.path or "/",
        "",
        urlencode(redacted),
        "",
    ))


def attach_api_capture(page: Any, allowed_hosts: set[str]) -> list[CapturedApiEvent]:
    """Attach a Playwright response listener to capture redacted XHR/Fetch metadata."""
    captured: list[CapturedApiEvent] = []
    seen: set[tuple[str, str]] = set()
    normalized_hosts = {h.lower() for h in allowed_hosts if h}

    def _on_response(response: Any) -> None:
        req = getattr(response, "request", None)
        if req is None:
            return
        rtype = str(getattr(req, "resource_type", "")).lower()
        if rtype not in ("xhr", "fetch"):
            return

        raw_url = str(getattr(response, "url", "") or getattr(req, "url", ""))
        parsed = urlparse(raw_url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme.lower() not in ("http", "https") or host not in normalized_hosts:
            return

        redacted_url = _redact_url(raw_url)
        method = str(getattr(req, "method", "GET")).upper()
        key = (method, redacted_url)
        if key in seen:
            return
        seen.add(key)

        headers = getattr(response, "headers", {}) or {}
        ct = str(headers.get("content-type", "")).split(";")[0].strip().lower()
        status = int(getattr(response, "status", 0) or 0)

        captured.append(CapturedApiEvent(
            url=redacted_url,
            method=method,
            status=status,
            resource_type=rtype,
            content_type=ct,
        ))

    if hasattr(page, "on"):
        page.on("response", _on_response)
    return captured
