"""Shared pytest fixtures for offline-safe server tests."""

import socket

import pytest

_FAKE_PUBLIC_HOSTS = {
    "api.example.com": "93.184.216.34",
    "app.example.com": "93.184.216.34",
    "example.com": "93.184.216.34",
    "example.test": "93.184.216.34",
}


@pytest.fixture(autouse=True)
def _block_real_dns(monkeypatch):
    """Replace socket.getaddrinfo so tests never reach real DNS."""

    def _fake_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        norm = (host or "").rstrip(".").lower()
        ip = _FAKE_PUBLIC_HOSTS.get(norm)
        if ip is None:
            raise socket.gaierror(f"Blocked DNS lookup in test for host: {host}")
        sock_type = type or socket.SOCK_STREAM
        return [(socket.AF_INET, sock_type, 6, "", (ip, port or 443))]

    monkeypatch.setattr(socket, "getaddrinfo", _fake_getaddrinfo)
