import io
import os

import pytest

from httpx._utils import (
    URLPattern,
    get_environment_proxies,
    is_ipv4_hostname,
    is_ipv6_hostname,
    peek_filelike_length,
    primitive_value_to_str,
    to_bytes,
    to_bytes_or_str,
    to_str,
    unquote,
)
from httpx._urls import URL


def test_primitive_value_to_str_true():
    assert primitive_value_to_str(True) == "true"


def test_primitive_value_to_str_false():
    assert primitive_value_to_str(False) == "false"


def test_primitive_value_to_str_none():
    assert primitive_value_to_str(None) == ""


def test_primitive_value_to_str_int():
    assert primitive_value_to_str(42) == "42"


def test_primitive_value_to_str_float():
    assert primitive_value_to_str(3.14) == "3.14"


def test_primitive_value_to_str_str():
    assert primitive_value_to_str("hello") == "hello"


def test_to_bytes_from_str():
    assert to_bytes("hello") == b"hello"


def test_to_bytes_from_bytes():
    assert to_bytes(b"hello") == b"hello"


def test_to_bytes_encoding():
    assert to_bytes("héllo", encoding="utf-8") == "héllo".encode("utf-8")


def test_to_str_from_str():
    assert to_str("hello") == "hello"


def test_to_str_from_bytes():
    assert to_str(b"hello") == "hello"


def test_to_str_encoding():
    encoded = "héllo".encode("utf-8")
    assert to_str(encoded, encoding="utf-8") == "héllo"


def test_to_bytes_or_str_with_str_match():
    result = to_bytes_or_str("hello", "some_str")
    assert result == "hello"
    assert isinstance(result, str)


def test_to_bytes_or_str_with_bytes_match():
    result = to_bytes_or_str("hello", b"some_bytes")
    assert result == b"hello"
    assert isinstance(result, bytes)


def test_unquote_quoted():
    assert unquote('"hello"') == "hello"


def test_unquote_not_quoted():
    assert unquote("hello") == "hello"


def test_unquote_single_quote_not_stripped():
    assert unquote("'hello'") == "'hello'"


def test_peek_filelike_length_real_file(tmp_path):
    f = tmp_path / "testfile.bin"
    f.write_bytes(b"hello world")
    with open(f, "rb") as fh:
        length = peek_filelike_length(fh)
    assert length == 11


def test_peek_filelike_length_bytesio():
    stream = io.BytesIO(b"hello world")
    length = peek_filelike_length(stream)
    assert length == 11
    assert stream.tell() == 0


def test_peek_filelike_length_no_seek():
    class NoSeekStream:
        def fileno(self):
            raise OSError

        def tell(self):
            raise OSError

    result = peek_filelike_length(NoSeekStream())
    assert result is None


def test_peek_filelike_length_no_fileno():
    class NoFileno:
        def fileno(self):
            raise AttributeError

        def tell(self):
            return 0

        def seek(self, *args):
            return 5

    result = peek_filelike_length(NoFileno())
    assert result == 5


def test_urlpattern_init_scheme_only():
    p = URLPattern("https://")
    assert p.scheme == "https"
    assert p.host == ""
    assert p.port is None
    assert p.host_regex is None


def test_urlpattern_init_all_scheme():
    p = URLPattern("all://")
    assert p.scheme == ""


def test_urlpattern_init_with_host():
    p = URLPattern("https://example.com")
    assert p.scheme == "https"
    assert p.host == "example.com"
    assert p.host_regex is not None


def test_urlpattern_init_wildcard_subdomain():
    p = URLPattern("https://*.example.com")
    assert p.host_regex is not None
    assert p.host_regex.match("www.example.com")
    assert not p.host_regex.match("example.com")


def test_urlpattern_init_wildcard_host():
    p = URLPattern("https://*example.com")
    assert p.host_regex is not None
    assert p.host_regex.match("www.example.com")
    assert p.host_regex.match("example.com")
    assert not p.host_regex.match("wwwgoogle.com")


def test_urlpattern_init_invalid():
    with pytest.raises(ValueError):
        URLPattern("https")


def test_urlpattern_init_with_port():
    p = URLPattern("https://example.com:8080")
    assert p.port == 8080


def test_urlpattern_matches_scheme_mismatch():
    p = URLPattern("https://")
    assert not p.matches(URL("http://example.com"))


def test_urlpattern_matches_scheme_match():
    p = URLPattern("https://")
    assert p.matches(URL("https://example.com"))


def test_urlpattern_matches_host_mismatch():
    p = URLPattern("https://example.com")
    assert not p.matches(URL("https://other.com"))


def test_urlpattern_matches_host_match():
    p = URLPattern("https://example.com")
    assert p.matches(URL("https://example.com"))


def test_urlpattern_matches_port_mismatch():
    p = URLPattern("https://example.com:8080")
    assert not p.matches(URL("https://example.com:9090"))


def test_urlpattern_matches_port_match():
    p = URLPattern("https://example.com:8080")
    assert p.matches(URL("https://example.com:8080"))


def test_urlpattern_matches_wildcard():
    p = URLPattern("all://")
    assert p.matches(URL("http://example.com"))
    assert p.matches(URL("https://example.com"))


def test_urlpattern_priority_with_port():
    p = URLPattern("https://example.com:8080")
    assert p.priority[0] == 0


def test_urlpattern_priority_without_port():
    p = URLPattern("https://example.com")
    assert p.priority[0] == 1


def test_urlpattern_priority_ordering():
    p1 = URLPattern("https://example.com:8080")
    p2 = URLPattern("https://example.com")
    assert p1 < p2


def test_urlpattern_hash():
    p1 = URLPattern("https://example.com")
    p2 = URLPattern("https://example.com")
    assert hash(p1) == hash(p2)


def test_urlpattern_eq_same():
    p1 = URLPattern("https://example.com")
    p2 = URLPattern("https://example.com")
    assert p1 == p2


def test_urlpattern_eq_different():
    p1 = URLPattern("https://example.com")
    p2 = URLPattern("http://example.com")
    assert p1 != p2


def test_urlpattern_eq_non_urlpattern():
    p = URLPattern("https://example.com")
    assert p != "https://example.com"


def test_is_ipv4_hostname_valid():
    assert is_ipv4_hostname("192.168.0.1") is True


def test_is_ipv4_hostname_with_cidr():
    assert is_ipv4_hostname("192.168.0.0/24") is True


def test_is_ipv4_hostname_invalid():
    assert is_ipv4_hostname("example.com") is False


def test_is_ipv4_hostname_ipv6():
    assert is_ipv4_hostname("::1") is False


def test_is_ipv6_hostname_valid():
    assert is_ipv6_hostname("::1") is True


def test_is_ipv6_hostname_full():
    assert is_ipv6_hostname("2001:db8::1") is True


def test_is_ipv6_hostname_invalid():
    assert is_ipv6_hostname("example.com") is False


def test_is_ipv6_hostname_ipv4():
    assert is_ipv6_hostname("192.168.0.1") is False


def test_get_environment_proxies_empty(monkeypatch):
    monkeypatch.setattr("httpx._utils.getproxies", lambda: {})
    result = get_environment_proxies()
    assert result == {}


def test_get_environment_proxies_http(monkeypatch):
    monkeypatch.setattr("httpx._utils.getproxies", lambda: {"http": "proxy.example.com"})
    result = get_environment_proxies()
    assert result == {"http://": "http://proxy.example.com"}


def test_get_environment_proxies_http_with_scheme(monkeypatch):
    monkeypatch.setattr("httpx._utils.getproxies", lambda: {"http": "http://proxy.example.com"})
    result = get_environment_proxies()
    assert result == {"http://": "http://proxy.example.com"}


def test_get_environment_proxies_https(monkeypatch):
    monkeypatch.setattr("httpx._utils.getproxies", lambda: {"https": "https://proxy.example.com"})
    result = get_environment_proxies()
    assert result == {"https://": "https://proxy.example.com"}


def test_get_environment_proxies_no_proxy_wildcard(monkeypatch):
    monkeypatch.setattr(
        "httpx._utils.getproxies",
        lambda: {"http": "http://proxy.example.com", "no": "*"},
    )
    result = get_environment_proxies()
    assert result == {}


def test_get_environment_proxies_no_proxy_domain(monkeypatch):
    monkeypatch.setattr("httpx._utils.getproxies", lambda: {"no": "google.com"})
    result = get_environment_proxies()
    assert "all://*google.com" in result
    assert result["all://*google.com"] is None


def test_get_environment_proxies_no_proxy_dotdomain(monkeypatch):
    monkeypatch.setattr("httpx._utils.getproxies", lambda: {"no": ".google.com"})
    result = get_environment_proxies()
    assert "all://*.google.com" in result
    assert result["all://*.google.com"] is None


def test_get_environment_proxies_no_proxy_localhost(monkeypatch):
    monkeypatch.setattr("httpx._utils.getproxies", lambda: {"no": "localhost"})
    result = get_environment_proxies()
    assert result.get("all://localhost") is None


def test_get_environment_proxies_no_proxy_ipv4(monkeypatch):
    monkeypatch.setattr("httpx._utils.getproxies", lambda: {"no": "192.168.0.1"})
    result = get_environment_proxies()
    assert result.get("all://192.168.0.1") is None


def test_get_environment_proxies_no_proxy_ipv6(monkeypatch):
    monkeypatch.setattr("httpx._utils.getproxies", lambda: {"no": "::1"})
    result = get_environment_proxies()
    assert result.get("all://[::1]") is None


def test_get_environment_proxies_no_proxy_with_scheme(monkeypatch):
    monkeypatch.setattr("httpx._utils.getproxies", lambda: {"no": "http://example.com"})
    result = get_environment_proxies()
    assert result.get("http://example.com") is None
