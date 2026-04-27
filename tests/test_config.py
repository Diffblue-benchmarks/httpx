import pytest
import ssl

from httpx._config import (
    Limits,
    Proxy,
    Timeout,
    create_ssl_context,
)


# create_ssl_context tests

def test_create_ssl_context_verify_true_default():
    ctx = create_ssl_context(verify=True, trust_env=True)
    assert isinstance(ctx, ssl.SSLContext)


def test_create_ssl_context_verify_false():
    ctx = create_ssl_context(verify=False)
    assert isinstance(ctx, ssl.SSLContext)
    assert ctx.check_hostname is False
    assert ctx.verify_mode == ssl.CERT_NONE


def test_create_ssl_context_verify_ssl_context():
    existing_ctx = ssl.create_default_context()
    ctx = create_ssl_context(verify=existing_ctx)
    assert ctx is existing_ctx


def test_create_ssl_context_returns_ssl_context():
    ctx = create_ssl_context()
    assert isinstance(ctx, ssl.SSLContext)


# Timeout tests

def test_timeout_with_single_value():
    t = Timeout(5.0)
    assert t.connect == 5.0
    assert t.read == 5.0
    assert t.write == 5.0
    assert t.pool == 5.0


def test_timeout_with_none():
    t = Timeout(None)
    assert t.connect is None
    assert t.read is None
    assert t.write is None
    assert t.pool is None


def test_timeout_with_timeout_instance():
    t1 = Timeout(5.0)
    t2 = Timeout(t1)
    assert t2.connect == 5.0
    assert t2.read == 5.0
    assert t2.write == 5.0
    assert t2.pool == 5.0


def test_timeout_with_tuple_two():
    t = Timeout((5.0, 10.0))
    assert t.connect == 5.0
    assert t.read == 10.0
    assert t.write is None
    assert t.pool is None


def test_timeout_with_tuple_four():
    t = Timeout((1.0, 2.0, 3.0, 4.0))
    assert t.connect == 1.0
    assert t.read == 2.0
    assert t.write == 3.0
    assert t.pool == 4.0


def test_timeout_all_explicit():
    t = Timeout(connect=1.0, read=2.0, write=3.0, pool=4.0)
    assert t.connect == 1.0
    assert t.read == 2.0
    assert t.write == 3.0
    assert t.pool == 4.0


def test_timeout_default_with_override():
    t = Timeout(5.0, connect=10.0)
    assert t.connect == 10.0
    assert t.read == 5.0
    assert t.write == 5.0
    assert t.pool == 5.0


def test_timeout_default_with_none_override():
    t = Timeout(5.0, pool=None)
    assert t.connect == 5.0
    assert t.read == 5.0
    assert t.write == 5.0
    assert t.pool is None


def test_timeout_raises_when_unset_and_no_explicit():
    with pytest.raises(ValueError):
        Timeout()


def test_timeout_as_dict():
    t = Timeout(5.0)
    d = t.as_dict()
    assert d == {"connect": 5.0, "read": 5.0, "write": 5.0, "pool": 5.0}


def test_timeout_eq():
    t1 = Timeout(5.0)
    t2 = Timeout(5.0)
    assert t1 == t2


def test_timeout_eq_different():
    t1 = Timeout(5.0)
    t2 = Timeout(10.0)
    assert t1 != t2


def test_timeout_eq_non_timeout():
    t = Timeout(5.0)
    assert t != "5.0"


def test_timeout_repr_uniform():
    t = Timeout(5.0)
    assert repr(t) == "Timeout(timeout=5.0)"


def test_timeout_repr_mixed():
    t = Timeout(5.0, connect=10.0)
    assert repr(t) == "Timeout(connect=10.0, read=5.0, write=5.0, pool=5.0)"


# Limits tests

def test_limits_defaults():
    lim = Limits()
    assert lim.max_connections is None
    assert lim.max_keepalive_connections is None
    assert lim.keepalive_expiry == 5.0


def test_limits_custom():
    lim = Limits(max_connections=100, max_keepalive_connections=20, keepalive_expiry=30.0)
    assert lim.max_connections == 100
    assert lim.max_keepalive_connections == 20
    assert lim.keepalive_expiry == 30.0


def test_limits_eq():
    l1 = Limits(max_connections=10)
    l2 = Limits(max_connections=10)
    assert l1 == l2


def test_limits_eq_different():
    l1 = Limits(max_connections=10)
    l2 = Limits(max_connections=20)
    assert l1 != l2


def test_limits_eq_non_limits():
    l = Limits()
    assert l != "limits"


def test_limits_repr():
    lim = Limits(max_connections=100, max_keepalive_connections=20, keepalive_expiry=5.0)
    assert repr(lim) == "Limits(max_connections=100, max_keepalive_connections=20, keepalive_expiry=5.0)"


# Proxy tests

def test_proxy_basic():
    p = Proxy("http://localhost:8080")
    assert str(p.url) == "http://localhost:8080"
    assert p.auth is None
    assert p.ssl_context is None


def test_proxy_https():
    p = Proxy("https://proxy.example.com")
    assert p.url.scheme == "https"


def test_proxy_socks5():
    p = Proxy("socks5://proxy.example.com")
    assert p.url.scheme == "socks5"


def test_proxy_invalid_scheme():
    with pytest.raises(ValueError):
        Proxy("ftp://proxy.example.com")


def test_proxy_with_auth_in_url():
    p = Proxy("http://user:pass@proxy.example.com")
    assert p.auth == ("user", "pass")
    assert p.url.username == ""
    assert p.url.password == ""


def test_proxy_with_explicit_auth():
    p = Proxy("http://proxy.example.com", auth=("user", "pass"))
    assert p.auth == ("user", "pass")


def test_proxy_raw_auth_none():
    p = Proxy("http://proxy.example.com")
    assert p.raw_auth is None


def test_proxy_raw_auth():
    p = Proxy("http://proxy.example.com", auth=("user", "pass"))
    assert p.raw_auth == (b"user", b"pass")


def test_proxy_repr_no_auth():
    p = Proxy("http://proxy.example.com")
    assert repr(p) == "Proxy('http://proxy.example.com')"


def test_proxy_repr_with_auth():
    p = Proxy("http://proxy.example.com", auth=("user", "secret"))
    r = repr(p)
    assert "user" in r
    assert "********" in r
    assert "secret" not in r


def test_proxy_repr_with_headers():
    p = Proxy("http://proxy.example.com", headers={"X-Custom": "value"})
    r = repr(p)
    assert "headers" in r
