"""
Unit tests for httpx._urls (URL and QueryParams classes).
"""
import pytest
from httpx import URL, QueryParams


# ── URL.__init__ ──────────────────────────────────────────────────────────────

def test_url_init_simple_str():
    url = URL("https://example.com/path")
    assert url.scheme == "https"
    assert url.host == "example.com"


def test_url_init_from_url_instance():
    base = URL("https://example.com/path")
    url = URL(base)
    assert str(url) == str(base)


def test_url_init_with_kwargs_scheme():
    url = URL("https://example.com", scheme="http")
    assert url.scheme == "http"


def test_url_init_invalid_kwarg_raises():
    with pytest.raises(TypeError, match="invalid keyword argument"):
        URL("https://example.com", invalid_kwarg="value")


def test_url_init_wrong_type_for_kwarg_raises():
    with pytest.raises(TypeError, match="must be str"):
        URL("https://example.com", scheme=123)


def test_url_init_bytes_kwarg_decoded():
    url = URL("https://example.com", query=b"a=1")
    assert url.query == b"a=1"


def test_url_init_params_kwarg():
    url = URL("https://example.com", params={"a": "1"})
    assert url.query == b"a=1"


def test_url_init_empty_params_kwarg():
    url = URL("https://example.com", params={})
    assert url.query == b""


def test_url_init_invalid_type_raises():
    with pytest.raises(TypeError, match="Invalid type for url"):
        URL(12345)  # type: ignore


# ── URL.scheme ────────────────────────────────────────────────────────────────

def test_url_scheme_lowercase():
    url = URL("HTTPS://example.com")
    assert url.scheme == "https"


def test_url_scheme_http():
    url = URL("http://example.com")
    assert url.scheme == "http"


# ── URL.raw_scheme ────────────────────────────────────────────────────────────

def test_url_raw_scheme_bytes():
    url = URL("https://example.com")
    assert url.raw_scheme == b"https"


def test_url_raw_scheme_http():
    url = URL("http://example.com")
    assert url.raw_scheme == b"http"


# ── URL.userinfo ──────────────────────────────────────────────────────────────

def test_url_userinfo_bytes():
    url = URL("https://jo%40email.com:a%20secret@example.com")
    assert url.userinfo == b"jo%40email.com:a%20secret"


def test_url_userinfo_empty():
    url = URL("https://example.com")
    assert url.userinfo == b""


# ── URL.username ──────────────────────────────────────────────────────────────

def test_url_username_decoded():
    url = URL("https://jo%40email.com:secret@example.com")
    assert url.username == "jo@email.com"


def test_url_username_empty():
    url = URL("https://example.com")
    assert url.username == ""


# ── URL.password ──────────────────────────────────────────────────────────────

def test_url_password_decoded():
    url = URL("https://user:a%20secret@example.com")
    assert url.password == "a secret"


def test_url_password_empty():
    url = URL("https://example.com")
    assert url.password == ""


# ── URL.host ──────────────────────────────────────────────────────────────────

def test_url_host_lowercase():
    url = URL("https://WWW.EXAMPLE.COM")
    assert url.host == "www.example.com"


def test_url_host_idna_encoded_decoded():
    url = URL("http://xn--fiqs8s.icom.museum")
    assert url.host == "中国.icom.museum"


def test_url_host_unicode():
    url = URL("http://中国.icom.museum")
    assert "icom.museum" in url.host


def test_url_host_ipv6():
    url = URL("https://[::ffff:192.168.0.1]")
    assert url.host == "::ffff:192.168.0.1"


def test_url_host_plain():
    url = URL("https://example.com")
    assert url.host == "example.com"


# ── URL.raw_host ──────────────────────────────────────────────────────────────

def test_url_raw_host_bytes():
    url = URL("https://example.com")
    assert url.raw_host == b"example.com"


def test_url_raw_host_idna():
    url = URL("http://中国.icom.museum")
    assert url.raw_host == b"xn--fiqs8s.icom.museum"


# ── URL.port ──────────────────────────────────────────────────────────────────

def test_url_port_none_for_default_http():
    url = URL("http://example.com:80")
    assert url.port is None


def test_url_port_none_for_default_https():
    url = URL("https://example.com:443")
    assert url.port is None


def test_url_port_non_default():
    url = URL("https://example.com:8080")
    assert url.port == 8080


def test_url_port_none_when_absent():
    url = URL("https://example.com")
    assert url.port is None


# ── URL.netloc ────────────────────────────────────────────────────────────────

def test_url_netloc_host_only():
    url = URL("https://example.com")
    assert url.netloc == b"example.com"


def test_url_netloc_host_with_port():
    url = URL("https://example.com:8080")
    assert url.netloc == b"example.com:8080"


# ── URL.path ──────────────────────────────────────────────────────────────────

def test_url_path_decoded():
    url = URL("https://example.com/pa%20th")
    assert url.path == "/pa th"


def test_url_path_default_slash():
    url = URL("https://example.com")
    assert url.path == "/"


def test_url_path_with_subpath():
    url = URL("https://example.com/a/b/c")
    assert url.path == "/a/b/c"


# ── URL.query ─────────────────────────────────────────────────────────────────

def test_url_query_bytes():
    url = URL("https://example.com/?filter=some%20search%20terms")
    assert url.query == b"filter=some%20search%20terms"


def test_url_query_empty_when_no_query():
    url = URL("https://example.com/")
    assert url.query == b""


def test_url_query_multiple_params():
    url = URL("https://example.com/?a=1&b=2")
    assert url.query == b"a=1&b=2"


# ── URL.params ────────────────────────────────────────────────────────────────

def test_url_params_returns_queryparams():
    url = URL("https://example.com/?a=1&b=2")
    assert isinstance(url.params, QueryParams)
    assert url.params.get("a") == "1"


def test_url_params_empty():
    url = URL("https://example.com/")
    assert len(url.params) == 0


# ── URL.raw_path ──────────────────────────────────────────────────────────────

def test_url_raw_path_with_query():
    url = URL("https://example.com/pa%20th?search=ab")
    assert url.raw_path == b"/pa%20th?search=ab"


def test_url_raw_path_no_query():
    url = URL("https://example.com/path")
    assert url.raw_path == b"/path"


def test_url_raw_path_default_slash():
    url = URL("https://example.com")
    assert url.raw_path == b"/"


def test_url_raw_path_with_empty_query():
    url = URL("https://example.com/?")
    # query is "" (empty string after ?), raw_path includes "?"
    assert b"/" in url.raw_path


# ── URL.fragment ──────────────────────────────────────────────────────────────

def test_url_fragment_decoded():
    url = URL("https://example.com/#anchor%20link")
    assert url.fragment == "anchor link"


def test_url_fragment_empty():
    url = URL("https://example.com/")
    assert url.fragment == ""


def test_url_fragment_plain():
    url = URL("https://example.com/#section1")
    assert url.fragment == "section1"


# ── URL.is_absolute_url ───────────────────────────────────────────────────────

def test_url_is_absolute_url_true():
    url = URL("https://example.com/path")
    assert url.is_absolute_url is True


def test_url_is_absolute_url_false_relative():
    url = URL("/path/to/resource")
    assert url.is_absolute_url is False


def test_url_is_relative_url_true():
    url = URL("/relative/path")
    assert url.is_relative_url is True


def test_url_is_relative_url_false_absolute():
    url = URL("https://example.com/")
    assert url.is_relative_url is False


# ── URL.copy_with ─────────────────────────────────────────────────────────────

def test_url_copy_with_scheme():
    url = URL("https://example.com/path")
    new_url = url.copy_with(scheme="http")
    assert new_url.scheme == "http"
    assert new_url.host == "example.com"


def test_url_copy_with_host():
    url = URL("https://example.com/path")
    new_url = url.copy_with(host="other.com")
    assert new_url.host == "other.com"


# ── URL.copy_set_param ────────────────────────────────────────────────────────

def test_url_copy_set_param():
    url = URL("https://example.com/?a=1")
    new_url = url.copy_set_param("a", "2")
    assert new_url.params.get("a") == "2"


def test_url_copy_set_param_new_key():
    url = URL("https://example.com/?a=1")
    new_url = url.copy_set_param("b", "3")
    assert new_url.params.get("b") == "3"
    assert new_url.params.get("a") == "1"


# ── URL.copy_add_param ────────────────────────────────────────────────────────

def test_url_copy_add_param():
    url = URL("https://example.com/?a=1")
    new_url = url.copy_add_param("a", "2")
    assert new_url.params.get_list("a") == ["1", "2"]


# ── URL.copy_remove_param ─────────────────────────────────────────────────────

def test_url_copy_remove_param():
    url = URL("https://example.com/?a=1&b=2")
    new_url = url.copy_remove_param("a")
    assert "a" not in new_url.params
    assert new_url.params.get("b") == "2"


# ── URL.copy_merge_params ─────────────────────────────────────────────────────

def test_url_copy_merge_params():
    url = URL("https://example.com/?a=1")
    new_url = url.copy_merge_params({"b": "2"})
    assert new_url.params.get("a") == "1"
    assert new_url.params.get("b") == "2"


# ── URL.join ──────────────────────────────────────────────────────────────────

def test_url_join_absolute_path():
    url = URL("https://www.example.com/test")
    joined = url.join("/new/path")
    assert joined.path == "/new/path"
    assert joined.host == "www.example.com"


def test_url_join_relative_path():
    url = URL("https://www.example.com/a/b")
    joined = url.join("c")
    assert "example.com" in str(joined)


def test_url_join_full_url():
    url = URL("https://www.example.com/test")
    joined = url.join("https://other.com/path")
    assert joined.host == "other.com"


# ── URL.__hash__ ──────────────────────────────────────────────────────────────

def test_url_hash():
    url = URL("https://example.com/")
    assert isinstance(hash(url), int)


def test_url_hash_equal_for_equal_urls():
    url1 = URL("https://example.com/")
    url2 = URL("https://example.com/")
    assert hash(url1) == hash(url2)


# ── URL.__eq__ ────────────────────────────────────────────────────────────────

def test_url_eq_two_urls():
    assert URL("https://example.com/") == URL("https://example.com/")


def test_url_eq_url_and_str():
    assert URL("https://example.com/") == "https://example.com/"


def test_url_not_eq_different():
    assert URL("https://example.com/") != URL("https://other.com/")


def test_url_not_eq_non_url():
    assert (URL("https://example.com/") == 42) is False


# ── URL.__str__ ───────────────────────────────────────────────────────────────

def test_url_str():
    url = URL("https://example.com/path")
    assert str(url) == "https://example.com/path"


# ── URL.__repr__ ──────────────────────────────────────────────────────────────

def test_url_repr():
    url = URL("https://example.com/path")
    assert repr(url) == "URL('https://example.com/path')"


def test_url_repr_with_password_masked():
    url = URL("https://user:secret@example.com/")
    assert "[secure]" in repr(url)
    assert "secret" not in repr(url)


def test_url_repr_with_port():
    url = URL("https://example.com:8080/path")
    assert "8080" in repr(url)


def test_url_repr_with_query():
    url = URL("https://example.com/path?a=1")
    assert "a=1" in repr(url)


def test_url_repr_with_fragment():
    url = URL("https://example.com/path#frag")
    assert "frag" in repr(url)


def test_url_repr_ipv6():
    url = URL("https://[::1]/path")
    assert repr(url).startswith("URL(")


# ── QueryParams.__init__ ──────────────────────────────────────────────────────

def test_queryparams_init_from_str():
    q = QueryParams("a=1&b=2")
    assert q.get("a") == "1"
    assert q.get("b") == "2"


def test_queryparams_init_from_bytes():
    q = QueryParams(b"a=1&b=2")
    assert q.get("a") == "1"


def test_queryparams_init_from_none():
    q = QueryParams(None)
    assert len(q) == 0


def test_queryparams_init_no_args():
    q = QueryParams()
    assert len(q) == 0


def test_queryparams_init_from_queryparams():
    q1 = QueryParams("a=1&b=2")
    q2 = QueryParams(q1)
    assert q2.get("a") == "1"


def test_queryparams_init_from_list():
    q = QueryParams([("a", "1"), ("a", "2"), ("b", "3")])
    assert q.get_list("a") == ["1", "2"]
    assert q.get("b") == "3"


def test_queryparams_init_from_dict():
    q = QueryParams({"a": "1", "b": "2"})
    assert q.get("a") == "1"


def test_queryparams_init_from_dict_with_list_value():
    q = QueryParams({"a": ["1", "2"], "b": "3"})
    assert q.get_list("a") == ["1", "2"]


def test_queryparams_init_too_many_args_raises():
    with pytest.raises(AssertionError):
        QueryParams("a=1", "b=2")


def test_queryparams_init_args_and_kwargs_raises():
    with pytest.raises(AssertionError):
        QueryParams("a=1", b="2")


def test_queryparams_init_kwargs():
    q = QueryParams(a="1", b="2")
    assert q.get("a") == "1"


def test_queryparams_init_bool_values():
    q = QueryParams({"a": True, "b": False})
    assert q.get("a") == "true"
    assert q.get("b") == "false"


def test_queryparams_init_none_value():
    q = QueryParams({"a": None})
    assert q.get("a") == ""


# ── QueryParams.keys ─────────────────────────────────────────────────────────

def test_queryparams_keys():
    q = QueryParams("a=123&a=456&b=789")
    assert list(q.keys()) == ["a", "b"]


# ── QueryParams.values ────────────────────────────────────────────────────────

def test_queryparams_values_first_only():
    q = QueryParams("a=123&a=456&b=789")
    assert list(q.values()) == ["123", "789"]


# ── QueryParams.items ─────────────────────────────────────────────────────────

def test_queryparams_items_first_only():
    q = QueryParams("a=123&a=456&b=789")
    assert list(q.items()) == [("a", "123"), ("b", "789")]


# ── QueryParams.multi_items ───────────────────────────────────────────────────

def test_queryparams_multi_items():
    q = QueryParams("a=123&a=456&b=789")
    assert ("a", "123") in q.multi_items()
    assert ("a", "456") in q.multi_items()
    assert ("b", "789") in q.multi_items()


def test_queryparams_multi_items_order():
    q = QueryParams("a=123&a=456&b=789")
    assert q.multi_items() == [("a", "123"), ("a", "456"), ("b", "789")]


# ── QueryParams.get ───────────────────────────────────────────────────────────

def test_queryparams_get_existing():
    q = QueryParams("a=123&a=456")
    assert q.get("a") == "123"


def test_queryparams_get_missing_returns_default():
    q = QueryParams("a=123")
    assert q.get("z") is None


def test_queryparams_get_missing_custom_default():
    q = QueryParams("a=123")
    assert q.get("z", "default") == "default"


# ── QueryParams.get_list ──────────────────────────────────────────────────────

def test_queryparams_get_list():
    q = QueryParams("a=123&a=456&b=789")
    assert q.get_list("a") == ["123", "456"]


def test_queryparams_get_list_missing():
    q = QueryParams("a=123")
    assert q.get_list("z") == []


# ── QueryParams.set ───────────────────────────────────────────────────────────

def test_queryparams_set():
    q = QueryParams("a=123")
    q2 = q.set("a", "456")
    assert q2.get("a") == "456"


def test_queryparams_set_new_key():
    q = QueryParams("a=123")
    q2 = q.set("b", "789")
    assert q2.get("b") == "789"
    assert q2.get("a") == "123"


def test_queryparams_set_does_not_mutate():
    q = QueryParams("a=123")
    q.set("a", "456")
    assert q.get("a") == "123"


# ── QueryParams.add ───────────────────────────────────────────────────────────

def test_queryparams_add():
    q = QueryParams("a=123")
    q2 = q.add("a", "456")
    assert q2.get_list("a") == ["123", "456"]


def test_queryparams_add_new_key():
    q = QueryParams("a=123")
    q2 = q.add("b", "456")
    assert q2.get("b") == "456"


def test_queryparams_add_does_not_mutate():
    q = QueryParams("a=123")
    q.add("a", "456")
    assert q.get_list("a") == ["123"]


# ── QueryParams.remove ────────────────────────────────────────────────────────

def test_queryparams_remove():
    q = QueryParams("a=123&b=456")
    q2 = q.remove("a")
    assert "a" not in q2
    assert q2.get("b") == "456"


def test_queryparams_remove_missing_key():
    q = QueryParams("a=123")
    q2 = q.remove("z")
    assert q2.get("a") == "123"


def test_queryparams_remove_does_not_mutate():
    q = QueryParams("a=123")
    q.remove("a")
    assert q.get("a") == "123"


# ── QueryParams.merge ─────────────────────────────────────────────────────────

def test_queryparams_merge_adds_new_key():
    q = QueryParams("a=123")
    q2 = q.merge({"b": "456"})
    assert q2.get("a") == "123"
    assert q2.get("b") == "456"


def test_queryparams_merge_overwrites_existing():
    q = QueryParams("a=123")
    q2 = q.merge({"a": "456"})
    assert q2.get("a") == "456"


def test_queryparams_merge_none():
    q = QueryParams("a=123")
    q2 = q.merge(None)
    assert q2.get("a") == "123"


# ── QueryParams.__getitem__ ───────────────────────────────────────────────────

def test_queryparams_getitem():
    q = QueryParams("a=123&a=456")
    assert q["a"] == "123"


def test_queryparams_getitem_missing_raises():
    q = QueryParams("a=123")
    with pytest.raises(KeyError):
        _ = q["z"]


# ── QueryParams.__contains__ ──────────────────────────────────────────────────

def test_queryparams_contains_true():
    q = QueryParams("a=1&b=2")
    assert "a" in q


def test_queryparams_contains_false():
    q = QueryParams("a=1")
    assert "z" not in q


# ── QueryParams.__iter__ ──────────────────────────────────────────────────────

def test_queryparams_iter():
    q = QueryParams("a=1&b=2")
    assert set(q) == {"a", "b"}


# ── QueryParams.__len__ ───────────────────────────────────────────────────────

def test_queryparams_len():
    q = QueryParams("a=1&b=2")
    assert len(q) == 2


def test_queryparams_len_empty():
    q = QueryParams("")
    assert len(q) == 0


# ── QueryParams.__bool__ ──────────────────────────────────────────────────────

def test_queryparams_bool_true():
    q = QueryParams("a=1")
    assert bool(q) is True


def test_queryparams_bool_false():
    q = QueryParams("")
    assert bool(q) is False


# ── QueryParams.__hash__ ──────────────────────────────────────────────────────

def test_queryparams_hash():
    q = QueryParams("a=1")
    assert isinstance(hash(q), int)


def test_queryparams_hash_equal_for_same():
    q1 = QueryParams("a=1")
    q2 = QueryParams("a=1")
    assert hash(q1) == hash(q2)


# ── QueryParams.__eq__ ────────────────────────────────────────────────────────

def test_queryparams_eq_same():
    assert QueryParams("a=1&b=2") == QueryParams("a=1&b=2")


def test_queryparams_eq_different_order():
    assert QueryParams("a=1&b=2") == QueryParams("b=2&a=1")


def test_queryparams_not_eq_different():
    assert QueryParams("a=1") != QueryParams("a=2")


def test_queryparams_not_eq_non_queryparams():
    assert (QueryParams("a=1") == "a=1") is False


# ── QueryParams.__str__ ───────────────────────────────────────────────────────

def test_queryparams_str():
    q = QueryParams("a=1&b=2")
    s = str(q)
    assert "a=1" in s
    assert "b=2" in s


def test_queryparams_str_empty():
    q = QueryParams("")
    assert str(q) == ""


# ── QueryParams.__repr__ ──────────────────────────────────────────────────────

def test_queryparams_repr():
    q = QueryParams("a=1")
    r = repr(q)
    assert r.startswith("QueryParams(")
    assert "a=1" in r


def test_queryparams_repr_empty():
    q = QueryParams("")
    assert repr(q) == "QueryParams('')"


# ── QueryParams.update (immutability) ─────────────────────────────────────────

def test_queryparams_update_raises():
    q = QueryParams("a=1")
    with pytest.raises(RuntimeError, match="immutable"):
        q.update({"a": "2"})


# ── QueryParams.__setitem__ (immutability) ────────────────────────────────────

def test_queryparams_setitem_raises():
    q = QueryParams("a=1")
    with pytest.raises(RuntimeError, match="immutable"):
        q["a"] = "2"
