"""Automated tests for centralized IP validation, SSRF protection, DNS pinning, redirects, and scope."""

from __future__ import annotations

import logging
import socket
from unittest.mock import MagicMock

import httpcore
import httpx
import pytest

from core.http_client import PinnedDNSBackend, ScopeViolationError, ScopedHttpClient
from main import resolve_server_scan_scope
from security.ssrf import (
    SSRFProtectionError,
    ScanAuthorization,
    enforce_authorized_scope,
    normalize_host,
    reset_scan_scope,
    resolve_and_validate_host,
    set_scan_scope,
    validate_ip_address,
    validate_target_url,
)


def _fake_addrinfo(ip: str, port: int = 443):
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    sockaddr = (ip, port, 0, 0) if family == socket.AF_INET6 else (ip, port)
    return [(family, socket.SOCK_STREAM, 6, "", sockaddr)]


class TestIPValidation:
    @pytest.mark.parametrize("ip", ["93.184.216.34", "1.1.1.1", "2606:2800:220:1:248:1893:25c8:1946"])
    def test_valid_public_ips_allowed(self, ip: str):
        addr = validate_ip_address(ip)
        assert str(addr) == ip

    @pytest.mark.parametrize(
        "ip",
        [
            "127.0.0.1",
            "127.0.1.1",
            "::1",
            "10.0.0.1",
            "172.16.0.1",
            "192.168.1.1",
            "fc00::1",
            "fd12:3456:789a::1",
            "169.254.169.254",
            "100.100.100.200",
            "fd00:ec2::254",
            "fe80::1",
            "0.0.0.0",
            "::",
            "100.64.0.1",
            "224.0.0.1",
            "ff02::1",
            "192.0.2.1",
            "198.51.100.1",
            "203.0.113.1",
            "2001:db8::1",
            "::ffff:127.0.0.1",
            "::ffff:169.254.169.254",
            "fe80::1%eth0",
            "not-an-ip",
            "999.999.999.999",
        ],
    )
    def test_unsafe_and_invalid_ips_blocked(self, ip: str):
        with pytest.raises(SSRFProtectionError):
            validate_ip_address(ip)


class TestScopeNormalizationAndFailClosed:
    def test_normalize_host(self):
        assert normalize_host("Example.COM.") == "example.com"
        assert normalize_host("[2606:2800:220:1:248:1893:25c8:1946]") == "2606:2800:220:1:248:1893:25c8:1946"

    @pytest.mark.parametrize("bad_host", ["", "   ", "*.example.com", "user@example.com", "example.com/path"])
    def test_normalize_host_rejects_invalid(self, bad_host: str):
        with pytest.raises(SSRFProtectionError):
            normalize_host(bad_host)

    def test_empty_scope_fails_closed(self):
        with pytest.raises(SSRFProtectionError, match="empty"):
            validate_target_url("https://example.com/", set())

    def test_embedded_credentials_rejected(self):
        with pytest.raises(SSRFProtectionError, match="credentials"):
            validate_target_url("https://user:pass@example.com/", {"example.com"})

    def test_disallowed_scheme_rejected(self):
        with pytest.raises(SSRFProtectionError, match="scheme"):
            validate_target_url("file:///etc/passwd", {"example.com"})


class TestDNSResolutionAndPinning:
    def test_mixed_safe_and_unsafe_dns_rejected(self, monkeypatch):
        def fake_getaddrinfo(host, port, type=0):
            return _fake_addrinfo("93.184.216.34", port) + _fake_addrinfo("127.0.0.1", port)

        monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
        with pytest.raises(SSRFProtectionError):
            resolve_and_validate_host("example.com", 443)

    def test_dns_failure_rejected(self, monkeypatch):
        def fake_getaddrinfo(host, port, type=0):
            raise socket.gaierror("Name or service not known")

        monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
        with pytest.raises(SSRFProtectionError, match="DNS resolution failed"):
            resolve_and_validate_host("nonexistent.example.com", 443)

    def test_pinned_backend_connects_to_validated_ip(self, monkeypatch):
        monkeypatch.setattr(
            socket,
            "getaddrinfo",
            lambda host, port, type=0: _fake_addrinfo("93.184.216.34", port),
        )
        connected_targets: list[tuple[str, int]] = []

        def fake_super_connect(self, host, port, **kwargs):
            connected_targets.append((host, port))
            return MagicMock(spec=httpcore.NetworkStream)

        monkeypatch.setattr(httpcore.SyncBackend, "connect_tcp", fake_super_connect)

        backend = PinnedDNSBackend(frozenset({"example.com"}))
        backend.connect_tcp("example.com", 443)
        assert connected_targets == [("93.184.216.34", 443)]

    def test_pinned_backend_blocks_rebinding_before_connect(self, monkeypatch):
        monkeypatch.setattr(
            socket,
            "getaddrinfo",
            lambda host, port, type=0: _fake_addrinfo("169.254.169.254", port),
        )
        connected_targets: list[tuple[str, int]] = []

        def fake_super_connect(self, host, port, **kwargs):
            connected_targets.append((host, port))
            return MagicMock(spec=httpcore.NetworkStream)

        monkeypatch.setattr(httpcore.SyncBackend, "connect_tcp", fake_super_connect)

        backend = PinnedDNSBackend(frozenset({"example.com"}))
        with pytest.raises(SSRFProtectionError):
            backend.connect_tcp("example.com", 443)
        assert connected_targets == []


class TestRedirectValidation:
    def test_redirect_to_metadata_ip_blocked(self, monkeypatch):
        monkeypatch.setattr(
            socket,
            "getaddrinfo",
            lambda host, port, type=0: _fake_addrinfo("93.184.216.34", port or 443),
        )

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/start":
                return httpx.Response(302, headers={"Location": "http://169.254.169.254/latest/meta-data/"})
            return httpx.Response(200, text="ok")

        with ScopedHttpClient("example.com", requests_per_second=0, transport=httpx.MockTransport(handler)) as client:
            with pytest.raises(ScopeViolationError):
                client.request("GET", "https://example.com/start", follow_redirects=True)

    def test_safe_in_scope_redirect_allowed(self, monkeypatch):
        monkeypatch.setattr(
            socket,
            "getaddrinfo",
            lambda host, port, type=0: _fake_addrinfo("93.184.216.34", port or 443),
        )

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/start":
                return httpx.Response(302, headers={"Location": "https://example.com/final"})
            return httpx.Response(200, text="ok")

        with ScopedHttpClient("example.com", requests_per_second=0, transport=httpx.MockTransport(handler)) as client:
            resp = client.request("GET", "https://example.com/start", follow_redirects=True)
            assert resp.status_code == 200
            assert resp.text == "ok"


class TestAuthorizationAndLogging:
    def test_default_context_is_unauthorized_and_fails_closed(self):
        with pytest.raises(SSRFProtectionError, match="not authorized"):
            enforce_authorized_scope("https://example.com/")

    def test_server_scope_requires_authenticated_user_and_non_empty_scope(self, monkeypatch):
        monkeypatch.delenv("SECUREOPS_ALLOWED_HOSTS", raising=False)
        assert resolve_server_scan_scope({}, ["example.com"]).authorized is False
        assert resolve_server_scan_scope({"_id": "u1"}, []).authorized is False

        auth = resolve_server_scan_scope({"_id": "u1"}, ["Example.COM."])
        assert auth.authorized is True
        assert auth.allowed_hosts == frozenset({"example.com"})

    def test_server_allowlist_intersection(self, monkeypatch):
        monkeypatch.setenv("SECUREOPS_ALLOWED_HOSTS", "approved.example.com")
        auth = resolve_server_scan_scope({"_id": "u1"}, ["approved.example.com", "evil.com"])
        assert auth.authorized is True
        assert auth.allowed_hosts == frozenset({"approved.example.com"})

    def test_authorized_scope_context_allows_valid_target(self, monkeypatch):
        monkeypatch.setattr(
            socket,
            "getaddrinfo",
            lambda host, port, type=0: _fake_addrinfo("93.184.216.34", port or 443),
        )
        token = set_scan_scope(ScanAuthorization(authorized=True, allowed_hosts=frozenset({"example.com"})))
        try:
            url, ips = enforce_authorized_scope("https://example.com/api")
            assert url == "https://example.com/api"
            assert ips == ["93.184.216.34"]
        finally:
            reset_scan_scope(token)

    def test_blocked_attempt_logging_redacts_secrets(self, caplog):
        with caplog.at_level(logging.WARNING, logger="secureops.ssrf"):
            with pytest.raises(SSRFProtectionError):
                validate_target_url(
                    "https://user:supersecret@evil.com/path?api_key=sk-1234567890abcdef",
                    {"example.com"},
                )
        assert "supersecret" not in caplog.text
        assert "sk-1234567890abcdef" not in caplog.text


class TestBlackboxURLNormalization:
    def test_bare_hostname_normalized_to_https(self):
        from tools.backend.blackbox import _normalize_target_url

        assert _normalize_target_url("example.com") == "https://example.com"
        assert _normalize_target_url("https://example.com") == "https://example.com"

    @pytest.mark.parametrize("bad_url", ["", "   ", "ftp://example.com", "https://", "http:///path"])
    def test_malformed_or_empty_host_rejected(self, bad_url: str):
        from tools.backend.blackbox import _normalize_target_url

        with pytest.raises(ScopeViolationError):
            _normalize_target_url(bad_url)

    def test_normalized_url_still_enforces_ssrf(self, monkeypatch):
        from tools.backend.blackbox import run_blackbox_probes

        monkeypatch.setattr(
            socket,
            "getaddrinfo",
            lambda host, port, type=0: _fake_addrinfo("127.0.0.1", port or 443),
        )
        with pytest.raises(SSRFProtectionError):
            run_blackbox_probes("localhost", [])


class TestStreamContextVarLifecycle:
    @pytest.mark.anyio
    async def test_async_stream_resets_scope_on_completion_exception_and_cancel(self):
        import contextvars
        from security.ssrf import get_scan_scope

        async def _run_stream(raise_exc: bool = False):
            token = set_scan_scope(ScanAuthorization(authorized=True, allowed_hosts=frozenset({"example.com"})))
            try:
                assert get_scan_scope().authorized is True
                yield "chunk1"
                if raise_exc:
                    raise RuntimeError("boom")
                yield "chunk2"
            finally:
                reset_scan_scope(token)

        # Normal completion
        items = [x async for x in _run_stream()]
        assert items == ["chunk1", "chunk2"]
        assert get_scan_scope().authorized is False

        # Exception
        with pytest.raises(RuntimeError, match="boom"):
            async for _ in _run_stream(raise_exc=True):
                pass
        assert get_scan_scope().authorized is False

        # Cancellation (early break / aclose)
        gen = _run_stream()
        assert await gen.__anext__() == "chunk1"
        await gen.aclose()
        assert get_scan_scope().authorized is False

        # Separate context does not inherit unauthorized scope
        ctx = contextvars.copy_context()
        assert ctx.run(get_scan_scope).authorized is False


def test_validate_ip_address_nat64_public_allowed():
    """NAT64 (64:ff9b::/96) wrapping a public IPv4 address should unwrap and be allowed."""
    addr = validate_ip_address("64:ff9b::d8c6:4f83")
    assert str(addr) == "216.198.79.131"


@pytest.mark.parametrize(
    "nat64_ip",
    [
        "64:ff9b::7f00:1",      # 127.0.0.1 (loopback)
        "64:ff9b::a9fe:a9fe",   # 169.254.169.254 (metadata)
        "64:ff9b::0a00:0001",   # 10.0.0.1 (private)
        "64:ff9b::c0a8:0101",   # 192.168.1.1 (private)
    ],
)
def test_validate_ip_address_nat64_unsafe_blocked(nat64_ip: str):
    """NAT64 (64:ff9b::/96) wrapping an unsafe/private/metadata IPv4 address must be blocked."""
    with pytest.raises(SSRFProtectionError):
        validate_ip_address(nat64_ip)
