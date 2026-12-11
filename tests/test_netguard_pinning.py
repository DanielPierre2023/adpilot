"""netguard: IP pinning (DNS rebinding), special ranges, byte budgets, deadlines,
redirect re-validation and image pixel budgets. No real network."""
from __future__ import annotations

import gzip
import io
import socket

import pytest

from adpilot import netguard


class _Raw:
    def __init__(self, status=200, headers=None, body=b"", chunks=None, delay=0.0):
        self.status = status
        self.headers = headers or {"Content-Type": "text/html"}
        self._chunks = list(chunks) if chunks is not None else [body]
        self.delay = delay
        self.released = False

    def read1(self, n):
        import time

        if self.delay:
            time.sleep(self.delay)
        return self._chunks.pop(0) if self._chunks else b""

    def release_conn(self):
        self.released = True


def _dns(mapping):
    """getaddrinfo stub: host -> list of IPs, consumed one answer per call."""
    calls = {}

    def fake(host, port, *a, **k):
        answers = mapping[host]
        i = calls.get(host, 0)
        calls[host] = i + 1
        ip = answers[min(i, len(answers) - 1)]
        fam = socket.AF_INET6 if ":" in ip else socket.AF_INET
        return [(fam, socket.SOCK_STREAM, 6, "", (ip, port))]
    return fake, calls


@pytest.mark.parametrize("ip", [
    "100.64.0.1", "100.100.100.200", "fec0::1", "192.88.99.1", "169.254.169.254",
    "127.0.0.1", "10.1.2.3", "::ffff:127.0.0.1", "::ffff:10.0.0.1", "0.0.0.0",
    "224.0.0.1", "fd00::1", "fe80::1", "::1", "2002:7f00:1::1",
])
def test_special_ranges_are_not_public(ip):
    assert netguard._ip_is_public(ip) is False


def test_public_addresses_allowed():
    for ip in ("8.8.8.8", "1.1.1.1", "2606:4700:4700::1111"):
        assert netguard._ip_is_public(ip) is True


def test_connects_to_the_vetted_ip_not_a_second_resolution(monkeypatch):
    # first answer public, any later answer internal: a rebinding name
    fake, calls = _dns({"shop.example": ["93.184.216.34", "127.0.0.1"]})
    monkeypatch.setattr(socket, "getaddrinfo", fake)
    seen = {}

    def transport(method, scheme, ip, port, host, path, headers, timeout):
        seen.update(ip=ip, host=host, path=path, hostheader=headers["Host"])
        return _Raw(body=b"<html>ok</html>")

    monkeypatch.setattr(netguard, "_transport", transport)
    r = netguard.safe_get("https://shop.example/p?x=1")
    assert r.ok and r.text == "<html>ok</html>"
    assert seen == {"ip": "93.184.216.34", "host": "shop.example", "path": "/p?x=1",
                    "hostheader": "shop.example"}
    assert calls["shop.example"] == 1          # resolved once, never again


def test_redirect_to_internal_name_is_refused(monkeypatch):
    fake, _ = _dns({"a.example": ["93.184.216.34"], "evil.example": ["10.0.0.5"]})
    monkeypatch.setattr(socket, "getaddrinfo", fake)
    monkeypatch.setattr(netguard, "_transport", lambda *a, **k: _Raw(
        302, {"Location": "http://evil.example/admin"}))
    with pytest.raises(netguard.UnsafeURLError):
        netguard.safe_get("https://a.example/")


def test_byte_budget_counts_decompressed_bytes(monkeypatch):
    fake, _ = _dns({"a.example": ["93.184.216.34"]})
    monkeypatch.setattr(socket, "getaddrinfo", fake)
    monkeypatch.setattr(netguard, "_transport", lambda *a, **k: _Raw(
        200, {"Content-Type": "text/html"}, chunks=[b"x" * 65536] * 60))
    with pytest.raises(netguard.FetchLimitError):
        netguard.safe_get("https://a.example/", max_bytes=1_000_000)


def test_declared_content_length_over_cap_refused_before_reading(monkeypatch):
    fake, _ = _dns({"a.example": ["93.184.216.34"]})
    monkeypatch.setattr(socket, "getaddrinfo", fake)
    raw = _Raw(200, {"Content-Type": "text/css", "Content-Length": "999999999"}, body=b"a")
    monkeypatch.setattr(netguard, "_transport", lambda *a, **k: raw)
    with pytest.raises(netguard.FetchLimitError):
        netguard.safe_get("https://a.example/x.css")
    assert raw.released


def test_total_deadline(monkeypatch):
    fake, _ = _dns({"a.example": ["93.184.216.34"]})
    monkeypatch.setattr(socket, "getaddrinfo", fake)
    monkeypatch.setattr(netguard, "_transport", lambda *a, **k: _Raw(
        200, chunks=[b"a"] * 50, delay=0.03))
    with pytest.raises(netguard.FetchLimitError):
        netguard.safe_get("https://a.example/", deadline=0.2)


def test_credentials_and_bad_schemes_refused():
    for u in ("http://user:pw@8.8.8.8/", "file:///etc/passwd", "gopher://8.8.8.8/", "http:///x"):
        with pytest.raises(netguard.UnsafeURLError):
            netguard.safe_get(u)


def test_real_transport_gzip_bomb_is_bounded():
    """The real urllib3 response object decodes gzip chunk by chunk; the budget
    stops a bomb long before it is fully inflated."""
    import urllib3

    bomb = gzip.compress(b"\0" * 20_000_000)
    raw = urllib3.HTTPResponse(body=io.BytesIO(bomb), headers={"Content-Encoding": "gzip"},
                               status=200, preload_content=False, decode_content=True)
    import time

    with pytest.raises(netguard.FetchLimitError):
        netguard._read_body(raw, 1_000_000, time.monotonic() + 10)


def test_open_image_bytes_pixel_budget():
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 10, 10)).save(buf, "PNG")
    img = netguard.open_image_bytes(buf.getvalue(), mode="RGB")
    assert img.size == (64, 64)
    big = io.BytesIO()
    Image.new("1", (8000, 8000)).save(big, "PNG")          # tiny file, 64 MP canvas
    assert len(big.getvalue()) < 200_000
    with pytest.raises(ValueError):
        netguard.open_image_bytes(big.getvalue())


@pytest.mark.parametrize("ip", [
    "64:ff9b::7f00:1",          # NAT64 well-known prefix -> 127.0.0.1
    "64:ff9b::a9fe:a9fe",       # NAT64 -> 169.254.169.254 (cloud metadata)
    "64:ff9b::a00:1",           # NAT64 -> 10.0.0.1
    "::127.0.0.1",              # deprecated IPv4-compatible form
    "::a9fe:a9fe",
])
def test_ipv6_forms_embedding_internal_ipv4_are_not_public(ip):
    assert netguard._ip_is_public(ip) is False


def test_nat64_of_a_public_ipv4_is_allowed():
    assert netguard._ip_is_public("64:ff9b::808:808") is True       # 8.8.8.8
