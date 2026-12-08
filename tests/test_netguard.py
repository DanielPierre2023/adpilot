"""SSRF guard: block internal/loopback/metadata targets, allow public ones."""
from __future__ import annotations

import pytest

from adpilot import netguard


def test_public_ip_literals_allowed():
    assert netguard._host_is_public("8.8.8.8") is True
    assert netguard._host_is_public("1.1.1.1") is True


def test_internal_ip_literals_blocked():
    for ip in ("127.0.0.1", "10.0.0.1", "192.168.1.1", "172.16.0.1",
               "169.254.169.254", "0.0.0.0", "::1"):
        assert netguard._host_is_public(ip) is False, ip


def test_assert_safe_url_scheme_and_host():
    netguard.assert_safe_url("http://8.8.8.8/x")          # ok, no raise
    with pytest.raises(netguard.UnsafeURLError):
        netguard.assert_safe_url("http://127.0.0.1/")     # loopback
    with pytest.raises(netguard.UnsafeURLError):
        netguard.assert_safe_url("http://169.254.169.254/latest/meta-data/")  # cloud metadata
    with pytest.raises(netguard.UnsafeURLError):
        netguard.assert_safe_url("ftp://8.8.8.8/")        # bad scheme
    with pytest.raises(netguard.UnsafeURLError):
        netguard.assert_safe_url("file:///etc/passwd")    # no host / bad scheme
    with pytest.raises(netguard.UnsafeURLError):
        netguard.assert_safe_url("http://[::1]/")         # ipv6 loopback


def test_safe_get_refuses_before_network():
    # a blocked host must raise WITHOUT making a request (no network dependency)
    with pytest.raises(netguard.UnsafeURLError):
        netguard.safe_get("http://127.0.0.1:8080/admin")
