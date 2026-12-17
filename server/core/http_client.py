"""Rate-limited, scope-enforced, SSRF-protected httpx client shared across scanners."""

from __future__ import annotations

import time
from urllib.parse import urljoin, urlparse

import httpcore
import httpx

from security.ssrf import (
    SSRFProtectionError,
    log_blocked_attempt,
    normalize_host,
    resolve_and_validate_host,
    validate_target_url,
)


class ScopeViolationError(SSRFProtectionError):
    """Raised when a request targets a host outside the authorized scope or fails SSRF checks."""


class PinnedDNSBackend(httpcore.SyncBackend):
    """httpcore network backend that pins TCP connections to validated DNS IPs.

    By pinning at the socket-connection layer, httpx/httpcore still sees the original
    hostname for TLS SNI and certificate hostname verification while connecting to the
    exact IP address that passed SSRF validation (preventing DNS rebinding).
    """

    def __init__(self, allowed_hosts: frozenset[str]) -> None:
        super().__init__()
        self._allowed_hosts = allowed_hosts

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options=None,
    ) -> httpcore.NetworkStream:
        norm_host = normalize_host(host)
        if norm_host not in self._allowed_hosts:
            log_blocked_attempt("out_of_scope_connect", f"tcp://{norm_host}:{port}")
            raise ScopeViolationError(f"Out-of-scope host '{norm_host}'")

        validated_ips = resolve_and_validate_host(norm_host, port)
        pinned_ip = validated_ips[0]
        return super().connect_tcp(
            pinned_ip,
            port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )


def _create_pinned_transport(allowed_hosts: frozenset[str]) -> httpx.HTTPTransport:
    """Create an httpx.HTTPTransport backed by PinnedDNSBackend."""
    transport = httpx.HTTPTransport()
    # Swap the internal httpcore pool's network backend with our DNS-pinning backend.
    if hasattr(transport, "_pool") and hasattr(transport._pool, "_network_backend"):
        transport._pool._network_backend = PinnedDNSBackend(allowed_hosts)
    return transport


class ScopedHttpClient:
    """Thin wrapper around httpx.Client that enforces scope, SSRF protection, and rate limiting."""

    def __init__(
        self,
        allowed_host: str,
        requests_per_second: float = 5.0,
        timeout: float = 10.0,
        transport: httpx.BaseTransport | None = None,
        max_redirects: int = 5,
    ) -> None:
        raw_host = allowed_host.strip()
        if not raw_host:
            raise ScopeViolationError("allowed_host must not be empty.")
        # Support host:port or bare host for backward compatibility.
        parsed_allowed = urlparse(f"http://{raw_host}")
        if not parsed_allowed.hostname:
            raise ScopeViolationError(f"Invalid allowed_host: '{allowed_host}'")
        self.allowed_host = normalize_host(parsed_allowed.hostname)
        self.allowed_netloc = raw_host.lower()
        self.allowed_hosts = frozenset({self.allowed_host})
        self.min_interval = 1.0 / requests_per_second if requests_per_second > 0 else 0.0
        self.max_redirects = max_redirects
        self._last_request_time = 0.0

        effective_transport = transport if transport is not None else _create_pinned_transport(self.allowed_hosts)
        self._client = httpx.Client(
            timeout=timeout,
            follow_redirects=False,
            transport=effective_transport,
        )

    def _check_scope(self, url: str) -> None:
        parsed = urlparse(url)
        netloc = parsed.netloc.lower()
        hostname = parsed.hostname
        if not hostname:
            log_blocked_attempt("missing_host", url)
            raise ScopeViolationError(f"Missing host in URL '{url}'")
        norm_host = normalize_host(hostname)
        if norm_host != self.allowed_host and netloc != self.allowed_netloc:
            log_blocked_attempt("out_of_scope", url)
            raise ScopeViolationError(f"Out-of-scope host '{netloc}' (allowed: '{self.allowed_netloc}')")
        validate_target_url(url, self.allowed_hosts)

    def _throttle(self) -> None:
        if self.min_interval <= 0:
            return
        elapsed = time.monotonic() - self._last_request_time
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last_request_time = time.monotonic()

    def request(self, method: str, url: str, follow_redirects: bool = False, **kwargs) -> httpx.Response:
        """Send a scope-checked, SSRF-validated, rate-limited HTTP request."""
        self._check_scope(url)
        self._throttle()
        response = self._client.request(method, url, **kwargs)

        if not follow_redirects:
            return response

        redirects_followed = 0
        current_url = url
        while response.is_redirect and redirects_followed < self.max_redirects:
            location = response.headers.get("location")
            if not location:
                break
            next_url = urljoin(current_url, location)
            self._check_scope(next_url)
            self._throttle()
            response = self._client.request("GET", next_url, **kwargs)
            current_url = next_url
            redirects_followed += 1

        if response.is_redirect and redirects_followed >= self.max_redirects:
            log_blocked_attempt("too_many_redirects", current_url)
            raise ScopeViolationError(f"Exceeded maximum redirects ({self.max_redirects}).")

        return response

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "ScopedHttpClient":
        return self

    def __exit__(self, *args) -> None:
        self.close()
