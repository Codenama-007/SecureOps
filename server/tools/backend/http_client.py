"""Backward-compatible re-export of ScopedHttpClient from core.http_client."""

from core.http_client import ScopeViolationError, ScopedHttpClient

__all__ = ["ScopeViolationError", "ScopedHttpClient"]
