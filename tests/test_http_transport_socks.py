import pytest
import httpcore

from httpx import HTTPTransport
from httpx._transports.default import HTTPTransport


def test_http_transport_socks5_proxy():
    transport = HTTPTransport(proxy="socks5://localhost:1080")
    assert isinstance(transport._pool, httpcore.SOCKSProxy)


def test_http_transport_socks5h_proxy():
    transport = HTTPTransport(proxy="socks5h://localhost:1080")
    assert isinstance(transport._pool, httpcore.SOCKSProxy)


def test_http_transport_socks5_proxy_with_auth():
    transport = HTTPTransport(proxy="socks5://user:pass@localhost:1080")
    assert isinstance(transport._pool, httpcore.SOCKSProxy)
