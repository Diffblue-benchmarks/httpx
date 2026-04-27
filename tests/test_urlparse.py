"""
Tests for httpx/_urlparse.py
"""
import pytest

from httpx._urlparse import (
    PERCENT,
    ParseResult,
    encode_host,
    normalize_path,
    normalize_port,
    percent_encoded,
    quote,
    urlparse,
    validate_path,
)
from httpx._exceptions import InvalidURL


# ─── ParseResult.authority ───────────────────────────────────────────────────


def test_authority_simple_host():
    r = ParseResult(scheme="https", userinfo="", host="example.com", port=None, path="/", query=None, fragment=None)
    assert r.authority == "example.com"


def test_authority_with_port():
    r = ParseResult(scheme="https", userinfo="", host="example.com", port=8080, path="/", query=None, fragment=None)
    assert r.authority == "example.com:8080"


def test_authority_with_userinfo():
    r = ParseResult(scheme="https", userinfo="user:pass", host="example.com", port=None, path="/", query=None, fragment=None)
    assert r.authority == "user:pass@example.com"


def test_authority_ipv6_host():
    r = ParseResult(scheme="https", userinfo="", host="::1", port=None, path="/", query=None, fragment=None)
    assert r.authority == "[::1]"


def test_authority_ipv6_host_with_port():
    r = ParseResult(scheme="https", userinfo="", host="::1", port=8080, path="/", query=None, fragment=None)
    assert r.authority == "[::1]:8080"


# ─── ParseResult.netloc ──────────────────────────────────────────────────────


def test_netloc_simple_host():
    r = ParseResult(scheme="https", userinfo="", host="example.com", port=None, path="/", query=None, fragment=None)
    assert r.netloc == "example.com"


def test_netloc_with_port():
    r = ParseResult(scheme="https", userinfo="user", host="example.com", port=9000, path="/", query=None, fragment=None)
    assert r.netloc == "example.com:9000"


def test_netloc_ipv6():
    r = ParseResult(scheme="https", userinfo="", host="2001:db8::1", port=None, path="/", query=None, fragment=None)
    assert r.netloc == "[2001:db8::1]"


# ─── ParseResult.copy_with ───────────────────────────────────────────────────


def test_copy_with_no_kwargs_returns_same():
    r = urlparse("https://example.com/path")
    result = r.copy_with()
    assert result == r


def test_copy_with_changes_scheme():
    r = urlparse("https://example.com/path")
    result = r.copy_with(scheme="http")
    assert result.scheme == "http"
    assert result.host == "example.com"


def test_copy_with_changes_path():
    r = urlparse("https://example.com/old")
    result = r.copy_with(path="/new")
    assert result.path == "/new"


def test_copy_with_changes_query():
    r = urlparse("https://example.com/path")
    result = r.copy_with(query="foo=bar")
    assert result.query == "foo=bar"


def test_copy_with_changes_fragment():
    r = urlparse("https://example.com/path")
    result = r.copy_with(fragment="section1")
    assert result.fragment == "section1"


def test_copy_with_changes_authority():
    r = urlparse("https://example.com/path")
    result = r.copy_with(authority="other.com:9000")
    assert result.host == "other.com"
    assert result.port == 9000


# ─── ParseResult.__str__ ─────────────────────────────────────────────────────


def test_str_full_url():
    r = urlparse("https://example.com/path?q=1#frag")
    assert str(r) == "https://example.com/path?q=1#frag"


def test_str_no_scheme():
    r = ParseResult(scheme="", userinfo="", host="", port=None, path="/path", query=None, fragment=None)
    assert str(r) == "/path"


def test_str_with_query_no_fragment():
    r = urlparse("https://example.com/path?q=1")
    assert str(r) == "https://example.com/path?q=1"


def test_str_with_fragment_no_query():
    r = urlparse("https://example.com/path#section")
    assert str(r) == "https://example.com/path#section"


def test_str_empty_query():
    r = urlparse("https://example.com/path?")
    assert str(r) == "https://example.com/path?"


# ─── urlparse ────────────────────────────────────────────────────────────────


def test_urlparse_simple():
    r = urlparse("https://example.com/path")
    assert r.scheme == "https"
    assert r.host == "example.com"
    assert r.path == "/path"


def test_urlparse_too_long():
    with pytest.raises(InvalidURL, match="URL too long"):
        urlparse("https://example.com/" + "a" * 65536)


def test_urlparse_non_printable_char():
    with pytest.raises(InvalidURL, match="Invalid non-printable ASCII character"):
        urlparse("https://example.com/path\x00end")


def test_urlparse_non_printable_tab():
    with pytest.raises(InvalidURL, match="Invalid non-printable ASCII character"):
        urlparse("https://example.com/path\tend")


def test_urlparse_with_port_int():
    r = urlparse("", scheme="https", host="example.com", port=8080)
    assert r.port == 8080


def test_urlparse_with_netloc_kwarg():
    r = urlparse("", scheme="https", netloc="example.com:9000", path="/")
    assert r.host == "example.com"
    assert r.port == 9000


def test_urlparse_with_username_password():
    r = urlparse("", scheme="https", host="example.com", username="user", password="pass")
    assert "user" in r.userinfo
    assert "pass" in r.userinfo


def test_urlparse_with_username_only():
    r = urlparse("", scheme="https", host="example.com", username="user")
    assert r.userinfo == "user"


def test_urlparse_with_raw_path_with_query():
    r = urlparse("", scheme="https", host="example.com", raw_path="/path?q=1")
    assert r.path == "/path"
    assert r.query == "q=1"


def test_urlparse_with_raw_path_no_query():
    r = urlparse("", scheme="https", host="example.com", raw_path="/path")
    assert r.path == "/path"
    assert r.query is None


def test_urlparse_with_ipv6_host_kwarg():
    r = urlparse("", scheme="https", host="::1", path="/")
    assert r.host == "::1"


def test_urlparse_component_too_long():
    with pytest.raises(InvalidURL, match="too long"):
        urlparse("", scheme="https", host="example.com", path="/" + "x" * 65536)


def test_urlparse_component_non_printable():
    with pytest.raises(InvalidURL, match="Invalid non-printable ASCII character"):
        urlparse("", scheme="https", host="example.com", path="/path\tend")


def test_urlparse_invalid_component_regex():
    with pytest.raises(InvalidURL, match="Invalid URL component"):
        urlparse("", scheme="https", host="example.com", query="q#invalid")


def test_urlparse_with_query():
    r = urlparse("https://example.com/path?key=value")
    assert r.query == "key=value"


def test_urlparse_with_fragment():
    r = urlparse("https://example.com/path#anchor")
    assert r.fragment == "anchor"


def test_urlparse_normalize_scheme():
    r = urlparse("HTTPS://example.com/")
    assert r.scheme == "https"


def test_urlparse_normalizes_path():
    r = urlparse("https://example.com/path/./to/../end")
    assert r.path == "/path/end"


def test_urlparse_with_no_authority():
    r = urlparse("/relative/path")
    assert r.path == "/relative/path"
    assert r.host == ""


def test_urlparse_default_port_omitted_http():
    r = urlparse("http://example.com:80/path")
    assert r.port is None


def test_urlparse_default_port_omitted_https():
    r = urlparse("https://example.com:443/path")
    assert r.port is None


def test_urlparse_empty_string():
    r = urlparse("")
    assert r.scheme == ""
    assert r.host == ""
    assert r.path == ""


# ─── encode_host ─────────────────────────────────────────────────────────────


def test_encode_host_empty():
    assert encode_host("") == ""


def test_encode_host_ipv4():
    assert encode_host("127.0.0.1") == "127.0.0.1"


def test_encode_host_invalid_ipv4():
    with pytest.raises(InvalidURL, match="Invalid IPv4 address"):
        encode_host("999.999.999.999")


def test_encode_host_ipv6():
    assert encode_host("[::1]") == "::1"


def test_encode_host_invalid_ipv6():
    with pytest.raises(InvalidURL, match="Invalid IPv6 address"):
        encode_host("[invalid]")


def test_encode_host_ascii():
    assert encode_host("Example.COM") == "example.com"


def test_encode_host_idna():
    result = encode_host("münchen.de")
    assert result == "xn--mnchen-3ya.de"


def test_encode_host_invalid_idna():
    with pytest.raises(InvalidURL, match="Invalid IDNA hostname"):
        encode_host("\u200b.com")  # zero-width space, not allowed in IDNA


# ─── normalize_port ──────────────────────────────────────────────────────────


def test_normalize_port_none():
    assert normalize_port(None, "https") is None


def test_normalize_port_empty_string():
    assert normalize_port("", "https") is None


def test_normalize_port_valid():
    assert normalize_port("8080", "https") == 8080


def test_normalize_port_invalid():
    with pytest.raises(InvalidURL, match="Invalid port"):
        normalize_port("abc", "https")


def test_normalize_port_default_http():
    assert normalize_port("80", "http") is None


def test_normalize_port_default_https():
    assert normalize_port("443", "https") is None


def test_normalize_port_default_ftp():
    assert normalize_port("21", "ftp") is None


def test_normalize_port_default_ws():
    assert normalize_port("80", "ws") is None


def test_normalize_port_default_wss():
    assert normalize_port("443", "wss") is None


def test_normalize_port_non_default():
    assert normalize_port("8443", "https") == 8443


# ─── validate_path ───────────────────────────────────────────────────────────


def test_validate_path_with_authority_valid():
    validate_path("/path", has_scheme=True, has_authority=True)


def test_validate_path_with_authority_empty_ok():
    validate_path("", has_scheme=True, has_authority=True)


def test_validate_path_with_authority_no_slash():
    with pytest.raises(InvalidURL, match="must be empty or begin with"):
        validate_path("noslash", has_scheme=True, has_authority=True)


def test_validate_path_relative_double_slash():
    with pytest.raises(InvalidURL, match="cannot have a path starting with '//'"):
        validate_path("//bad", has_scheme=False, has_authority=False)


def test_validate_path_relative_colon():
    with pytest.raises(InvalidURL, match="cannot have a path starting with ':'"):
        validate_path(":bad", has_scheme=False, has_authority=False)


def test_validate_path_relative_valid():
    validate_path("relative/path", has_scheme=False, has_authority=False)


def test_validate_path_with_scheme_no_authority():
    validate_path("//fine", has_scheme=True, has_authority=False)


# ─── normalize_path ──────────────────────────────────────────────────────────


def test_normalize_path_no_dots():
    assert normalize_path("/path/to/resource") == "/path/to/resource"


def test_normalize_path_single_dot():
    assert normalize_path("/path/./to") == "/path/to"


def test_normalize_path_double_dot():
    # /path/to/.. -> removes 'to' -> /path
    assert normalize_path("/path/to/..") == "/path"


def test_normalize_path_complex():
    assert normalize_path("/path/./to/somewhere/..") == "/path/to"


def test_normalize_path_dotfile_not_affected():
    # A segment that contains dot but is not "." or ".."
    assert normalize_path("/path/file.txt") == "/path/file.txt"


def test_normalize_path_double_dot_at_root():
    result = normalize_path("/../etc")
    assert ".." not in result.split("/")


def test_normalize_path_trailing_dot():
    result = normalize_path("/path/.")
    assert result == "/path"


# ─── PERCENT ─────────────────────────────────────────────────────────────────


def test_PERCENT_ascii():
    assert PERCENT("A") == "%41"


def test_PERCENT_space():
    assert PERCENT(" ") == "%20"


def test_PERCENT_multibyte():
    result = PERCENT("é")
    assert result == "%C3%A9"


# ─── percent_encoded ─────────────────────────────────────────────────────────


def test_percent_encoded_safe_chars():
    result = percent_encoded("hello", safe="hello")
    assert result == "hello"


def test_percent_encoded_unsafe_chars():
    result = percent_encoded(" ", safe="")
    assert result == "%20"


def test_percent_encoded_mixed():
    result = percent_encoded("hello world", safe="")
    assert result == "hello%20world"


def test_percent_encoded_fast_path():
    # All unreserved chars, no encoding needed
    result = percent_encoded("abc123", safe="")
    assert result == "abc123"


# ─── quote ───────────────────────────────────────────────────────────────────


def test_quote_already_encoded():
    result = quote("hello%20world", safe="")
    assert result == "hello%20world"


def test_quote_encodes_unsafe():
    result = quote("hello world", safe="")
    assert result == "hello%20world"


def test_quote_safe_chars_not_encoded():
    result = quote("hello/world", safe="/")
    assert result == "hello/world"


def test_quote_mixed_encoded_and_raw():
    result = quote("a%20b c", safe="")
    assert result == "a%20b%20c"


def test_quote_empty_string():
    assert quote("", safe="") == ""


def test_quote_trailing_text_after_percent():
    # Test that text after the last %xx is also encoded
    result = quote("%20hello world", safe="")
    assert result == "%20hello%20world"
