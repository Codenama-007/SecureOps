"""Centralized IP validation, SSRF protection, and scan scope guardrails."""

from __future__ import annotations

import contextvars
import ipaddress
import logging
import socket
from dataclasses import dataclass
from urllib.parse import urlparse

from security.redaction import redact_text

logger = logging.getLogger("secureops.ssrf")

_BLOCKED_NETWORKS: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...] = (
    # IPv4 unsafe ranges
    ipaddress.ip_network("0.0.0.0/8"),          # Unspecified / "this" network
    ipaddress.ip_network("10.0.0.0/8"),         # Private (RFC 1918)
    ipaddress.ip_network("100.64.0.0/10"),      # CGNAT (RFC 6598)
    ipaddress.ip_network("127.0.0.0/8"),        # Loopback
    ipaddress.ip_network("169.254.0.0/16"),     # Link-local / AWS/GCP/Azure metadata
    ipaddress.ip_network("172.16.0.0/12"),      # Private (RFC 1918)
    ipaddress.ip_network("192.0.0.0/24"),       # IETF protocol assignments
    ipaddress.ip_network("192.0.2.0/24"),       # TEST-NET-1
    ipaddress.ip_network("192.168.0.0/16"),     # Private (RFC 1918)
    ipaddress.ip_network("198.18.0.0/15"),      # Benchmarking
    ipaddress.ip_network("198.51.100.0/24"),    # TEST-NET-2
    ipaddress.ip_network("203.0.113.0/24"),     # TEST-NET-3
    ipaddress.ip_network("224.0.0.0/4"),        # Multicast
    ipaddress.ip_network("240.0.0.0/4"),        # Reserved / broadcast
    # IPv6 unsafe ranges
    ipaddress.ip_network("::/128"),             # Unspecified
    ipaddress.ip_network("::1/128"),            # Loopback
    ipaddress.ip_network("100::/64"),           # Discard-only
    ipaddress.ip_network("2001:db8::/32"),      # Documentation
    ipaddress.ip_network("fc00::/7"),           # Unique local (private)
    ipaddress.ip_network("fe80::/10"),          # Link-local
    ipaddress.ip_network("ff00::/8"),           # Multicast
)

_METADATA_IPS: frozenset[str] = frozenset({
    "169.254.169.254",
    "100.100.100.200",
    "fd00:ec2::254",
})

_NAT64_PREFIX = ipaddress.ip_network("64:ff9b::/96")


class SSRFProtectionError(Exception):
    """Raised when a target URL, IP, DNS resolution, redirect, or scope check fails."""


@dataclass(frozen=True)
class ScanAuthorization:
    """Server-side scan authorization and approved scope."""

    authorized: bool = False
    allowed_hosts: frozenset[str] = frozenset()


_DEFAULT_SCOPE = ScanAuthorization(authorized=False, allowed_hosts=frozenset())
_SCAN_SCOPE_VAR: contextvars.ContextVar[ScanAuthorization] = contextvars.ContextVar(
    "secureops_scan_scope",
    default=_DEFAULT_SCOPE,
)


def get_scan_scope() -> ScanAuthorization:
    """Return the active ScanAuthorization for the current context (fail-closed default)."""
    return _SCAN_SCOPE_VAR.get()


def set_scan_scope(scope: ScanAuthorization) -> contextvars.Token[ScanAuthorization]:
    """Bind a ScanAuthorization to the current context."""
    return _SCAN_SCOPE_VAR.set(scope)


def reset_scan_scope(token: contextvars.Token[ScanAuthorization]) -> None:
    """Restore the previous ScanAuthorization."""
    _SCAN_SCOPE_VAR.reset(token)


def _sanitize_target_for_log(target: str) -> str:
    """Strip credentials, query strings, and fragments, and redact sensitive tokens."""
    try:
        parsed = urlparse(target)
        if parsed.scheme and parsed.hostname:
            port_part = f":{parsed.port}" if parsed.port else ""
            safe = f"{parsed.scheme.lower()}://{parsed.hostname}{port_part}{parsed.path or ''}"
            return redact_text(safe)
    except Exception:
        pass
    return redact_text(target.split("?", 1)[0].split("#", 1)[0])


def log_blocked_attempt(reason: str, target: str) -> None:
    """Log a blocked SSRF or scope violation without exposing sensitive data."""
    logger.warning(
        "SSRF/Scope blocked (%s): target=%s",
        redact_text(reason),
        _sanitize_target_for_log(target),
    )


def normalize_host(host: str) -> str:
    """Strictly normalize a hostname or IP literal for scope comparison."""
    if not isinstance(host, str):
        raise SSRFProtectionError("Host must be a string.")
    cleaned = host.strip().lower().rstrip(".")
    if not cleaned:
        raise SSRFProtectionError("Host must not be empty.")
    if any(ch in cleaned for ch in ("*", "/", "\\", "@", " ", "\t", "\n", "\r")):
        raise SSRFProtectionError(f"Invalid host format: '{_sanitize_target_for_log(cleaned)}'")
    if cleaned.startswith("[") and cleaned.endswith("]"):
        cleaned = cleaned[1:-1]
    if "%" in cleaned:
        raise SSRFProtectionError("IPv6 zone IDs are not permitted.")
    return cleaned


def validate_ip_address(ip_str: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    """Parse and validate an IPv4/IPv6 address, rejecting unsafe ranges."""
    cleaned = ip_str.strip()
    if cleaned.startswith("[") and cleaned.endswith("]"):
        cleaned = cleaned[1:-1]
    if "%" in cleaned:
        raise SSRFProtectionError("IPv6 zone IDs are not permitted.")
    try:
        addr = ipaddress.ip_address(cleaned)
    except ValueError as exc:
        raise SSRFProtectionError(f"Invalid IP address: '{_sanitize_target_for_log(ip_str)}'") from exc

    # Unwrap IPv4-mapped IPv6 addresses (e.g. ::ffff:127.0.0.1)
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped

    # Unwrap NAT64 well-known prefix (64:ff9b::/96, RFC 6052)
    if isinstance(addr, ipaddress.IPv6Address) and addr in _NAT64_PREFIX:
        addr = ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF)

    if str(addr) in _METADATA_IPS:
        raise SSRFProtectionError(f"Blocked metadata IP address: {addr}")

    if (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    ):
        raise SSRFProtectionError(f"Blocked unsafe IP address: {addr}")

    for net in _BLOCKED_NETWORKS:
        if addr in net:
            raise SSRFProtectionError(f"Blocked IP address in restricted range {net}: {addr}")

    return addr


def resolve_and_validate_host(hostname: str, port: int | None = None) -> list[str]:
    """Resolve hostname via DNS and validate every returned IPv4/IPv6 address."""
    norm_host = normalize_host(hostname)

    # If hostname is already an IP literal, validate it directly.
    try:
        addr = validate_ip_address(norm_host)
        return [str(addr)]
    except SSRFProtectionError:
        # Check if it was actually a malformed/blocked IP literal vs a domain name.
        try:
            ipaddress.ip_address(norm_host)
        except ValueError:
            pass
        else:
            raise

    try:
        infos = socket.getaddrinfo(norm_host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise SSRFProtectionError(f"DNS resolution failed for host '{norm_host}'") from exc

    if not infos:
        raise SSRFProtectionError(f"DNS resolution returned no addresses for host '{norm_host}'")

    validated_ips: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = sockaddr[0]
        addr = validate_ip_address(ip_str)
        ip_norm = str(addr)
        if ip_norm not in validated_ips:
            validated_ips.append(ip_norm)

    if not validated_ips:
        raise SSRFProtectionError(f"No valid IP addresses resolved for host '{norm_host}'")

    return validated_ips


def validate_target_url(
    url: str,
    allowed_hosts: frozenset[str] | set[str],
) -> tuple[str, list[str]]:
    """Validate URL scheme, credentials, fail-closed scope, and DNS-resolved IPs."""
    if not allowed_hosts:
        log_blocked_attempt("empty_scope", url)
        raise SSRFProtectionError("Scan scope is empty; failing closed.")

    try:
        parsed = urlparse(url)
    except ValueError as exc:
        log_blocked_attempt("malformed_url", url)
        raise SSRFProtectionError("Malformed target URL.") from exc

    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        log_blocked_attempt(f"disallowed_scheme:{scheme}", url)
        raise SSRFProtectionError(f"Disallowed URL scheme '{scheme}'.")

    if parsed.username is not None or parsed.password is not None:
        log_blocked_attempt("embedded_credentials", url)
        raise SSRFProtectionError("Embedded credentials in URL are not permitted.")

    raw_host = parsed.hostname
    if not raw_host:
        log_blocked_attempt("missing_host", url)
        raise SSRFProtectionError("Target URL is missing a hostname.")

    norm_host = normalize_host(raw_host)
    normalized_scope = {normalize_host(h) for h in allowed_hosts}
    if norm_host not in normalized_scope:
        log_blocked_attempt("out_of_scope", url)
        raise SSRFProtectionError(f"Out-of-scope host '{norm_host}'.")

    try:
        ips = resolve_and_validate_host(norm_host, parsed.port)
    except SSRFProtectionError as exc:
        log_blocked_attempt(str(exc), url)
        raise

    return url, ips


def enforce_authorized_scope(url: str) -> tuple[str, list[str]]:
    """Enforce backend authorization and approved scan scope from ScanScopeContext."""
    scope = get_scan_scope()
    if not scope.authorized:
        log_blocked_attempt("unauthorized", url)
        raise SSRFProtectionError("Scan is not authorized.")
    if not scope.allowed_hosts:
        log_blocked_attempt("empty_scope", url)
        raise SSRFProtectionError("Approved scan scope is empty.")
    return validate_target_url(url, scope.allowed_hosts)
