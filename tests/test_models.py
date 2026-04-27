"""
Unit tests for httpx/_models.py
"""
from __future__ import annotations

import pickle
import pytest

import httpx
from httpx._models import (
    Headers,
    Request,
    Response,
    Cookies,
    _is_known_encoding,
    _normalize_header_key,
    _normalize_header_value,
    _parse_content_type_charset,
    _parse_header_links,
    _obfuscate_sensitive_headers,
)
from httpx._content import ByteStream
from httpx._exceptions import (
    CookieConflict,
    HTTPStatusError,
    RequestNotRead,
    ResponseNotRead,
    StreamClosed,
    StreamConsumed,
)


# ── Helper functions ──────────────────────────────────────────────────────────

def test_is_known_encoding_known():
    assert _is_known_encoding("utf-8") is True


def test_is_known_encoding_unknown():
    assert _is_known_encoding("not-a-real-encoding") is False


def test_normalize_header_key_str():
    assert _normalize_header_key("Content-Type") == b"Content-Type"


def test_normalize_header_key_bytes():
    assert _normalize_header_key(b"Content-Type") == b"Content-Type"


def test_normalize_header_key_with_encoding():
    assert _normalize_header_key("Content-Type", "ascii") == b"Content-Type"


def test_normalize_header_value_bytes():
    assert _normalize_header_value(b"application/json") == b"application/json"


def test_normalize_header_value_str():
    assert _normalize_header_value("application/json") == b"application/json"


def test_normalize_header_value_invalid_type():
    with pytest.raises(TypeError):
        _normalize_header_value(123)  # type: ignore


def test_normalize_header_value_with_encoding():
    assert _normalize_header_value("text/html", "utf-8") == b"text/html"


def test_parse_content_type_charset_with_charset():
    result = _parse_content_type_charset("text/html; charset=utf-8")
    assert result == "utf-8"


def test_parse_content_type_charset_without_charset():
    result = _parse_content_type_charset("text/html")
    assert result is None


def test_parse_header_links_empty():
    assert _parse_header_links("") == []


def test_parse_header_links_single():
    links = _parse_header_links('<http://example.com>; rel="next"')
    assert len(links) == 1
    assert links[0]["url"] == "http://example.com"
    assert links[0]["rel"] == "next"


def test_parse_header_links_multiple():
    links = _parse_header_links(
        '<http://example.com/page2>; rel="next", <http://example.com/page1>; rel="prev"'
    )
    assert len(links) == 2
    assert links[0]["url"] == "http://example.com/page2"
    assert links[1]["url"] == "http://example.com/page1"


def test_parse_header_links_no_params():
    links = _parse_header_links("<http://example.com>")
    assert links[0]["url"] == "http://example.com"


def test_obfuscate_sensitive_headers_authorization():
    items = [("Authorization", "Bearer secret"), ("Content-Type", "text/html")]
    result = list(_obfuscate_sensitive_headers(items))
    assert result[0] == ("Authorization", "[secure]")
    assert result[1] == ("Content-Type", "text/html")


def test_obfuscate_sensitive_headers_proxy_authorization():
    items = [("Proxy-Authorization", "Basic abc")]
    result = list(_obfuscate_sensitive_headers(items))
    assert result[0] == ("Proxy-Authorization", "[secure]")


def test_obfuscate_sensitive_headers_bytes():
    items = [(b"authorization", b"secret")]
    result = list(_obfuscate_sensitive_headers(items))
    assert result[0] == (b"authorization", b"[secure]")


# ── Headers ───────────────────────────────────────────────────────────────────

def test_headers_init_none():
    h = Headers()
    assert len(h) == 0


def test_headers_init_from_dict():
    h = Headers({"Content-Type": "text/html", "X-Custom": "value"})
    assert h["content-type"] == "text/html"


def test_headers_init_from_list():
    h = Headers([("Content-Type", "text/html"), ("X-Custom", "value")])
    assert h["content-type"] == "text/html"


def test_headers_init_from_headers():
    original = Headers({"Content-Type": "text/html"})
    copy = Headers(original)
    assert copy["content-type"] == "text/html"


def test_headers_encoding_property():
    h = Headers({"Content-Type": "text/html"})
    assert h.encoding == "ascii"


def test_headers_encoding_setter():
    h = Headers()
    h.encoding = "utf-8"
    assert h.encoding == "utf-8"


def test_headers_raw():
    h = Headers({"Content-Type": "text/html"})
    raw = h.raw
    assert isinstance(raw, list)
    assert len(raw) == 1
    assert raw[0] == (b"Content-Type", b"text/html")


def test_headers_keys():
    h = Headers({"Content-Type": "text/html", "Accept": "*/*"})
    keys = list(h.keys())
    assert "content-type" in keys
    assert "accept" in keys


def test_headers_values():
    h = Headers({"Content-Type": "text/html"})
    values = list(h.values())
    assert "text/html" in values


def test_headers_values_multiple_same_key():
    h = Headers([("X-Header", "val1"), ("X-Header", "val2")])
    values = list(h.values())
    assert "val1, val2" in values


def test_headers_items():
    h = Headers({"Content-Type": "text/html"})
    items = list(h.items())
    assert ("content-type", "text/html") in items


def test_headers_items_multiple_same_key():
    h = Headers([("X-Header", "val1"), ("X-Header", "val2")])
    items = dict(h.items())
    assert items["x-header"] == "val1, val2"


def test_headers_multi_items():
    h = Headers([("X-Header", "val1"), ("X-Header", "val2")])
    items = h.multi_items()
    assert ("x-header", "val1") in items
    assert ("x-header", "val2") in items


def test_headers_get_existing():
    h = Headers({"Content-Type": "text/html"})
    assert h.get("content-type") == "text/html"


def test_headers_get_missing():
    h = Headers()
    assert h.get("content-type") is None


def test_headers_get_with_default():
    h = Headers()
    assert h.get("content-type", "default") == "default"


def test_headers_get_list():
    h = Headers([("Accept", "text/html"), ("Accept", "application/json")])
    values = h.get_list("accept")
    assert values == ["text/html", "application/json"]


def test_headers_get_list_split_commas():
    h = Headers({"Accept": "text/html, application/json"})
    values = h.get_list("accept", split_commas=True)
    assert "text/html" in values
    assert "application/json" in values


def test_headers_get_list_not_split_commas():
    h = Headers({"Accept": "text/html, application/json"})
    values = h.get_list("accept", split_commas=False)
    assert values == ["text/html, application/json"]


def test_headers_update():
    h = Headers({"Content-Type": "text/html"})
    h.update({"Content-Type": "application/json", "Accept": "*/*"})
    assert h["content-type"] == "application/json"
    assert h["accept"] == "*/*"


def test_headers_copy():
    h = Headers({"Content-Type": "text/html"})
    copy = h.copy()
    assert copy["content-type"] == "text/html"
    # Modifying copy doesn't affect original
    copy["X-Extra"] = "value"
    assert "x-extra" not in h


def test_headers_getitem_existing():
    h = Headers({"Content-Type": "text/html"})
    assert h["Content-Type"] == "text/html"


def test_headers_getitem_missing():
    h = Headers()
    with pytest.raises(KeyError):
        _ = h["Content-Type"]


def test_headers_getitem_multiple():
    h = Headers([("X-Header", "val1"), ("X-Header", "val2")])
    assert h["X-Header"] == "val1, val2"


def test_headers_setitem_new():
    h = Headers()
    h["Content-Type"] = "text/html"
    assert h["content-type"] == "text/html"


def test_headers_setitem_replace():
    h = Headers({"Content-Type": "text/html"})
    h["Content-Type"] = "application/json"
    assert h["content-type"] == "application/json"
    assert len(h) == 1


def test_headers_setitem_replace_multiple():
    h = Headers([("X-Header", "val1"), ("X-Header", "val2")])
    h["X-Header"] = "new-val"
    assert h["x-header"] == "new-val"
    assert len(h) == 1


def test_headers_delitem():
    h = Headers({"Content-Type": "text/html"})
    del h["Content-Type"]
    assert "content-type" not in h


def test_headers_delitem_missing():
    h = Headers()
    with pytest.raises(KeyError):
        del h["Content-Type"]


def test_headers_delitem_multiple():
    h = Headers([("X-Header", "val1"), ("X-Header", "val2")])
    del h["X-Header"]
    assert "x-header" not in h


def test_headers_contains_true():
    h = Headers({"Content-Type": "text/html"})
    assert "content-type" in h
    assert "Content-Type" in h


def test_headers_contains_false():
    h = Headers()
    assert "content-type" not in h


def test_headers_iter():
    h = Headers({"Content-Type": "text/html", "Accept": "*/*"})
    keys = list(h)
    assert "content-type" in keys
    assert "accept" in keys


def test_headers_len():
    h = Headers({"Content-Type": "text/html", "Accept": "*/*"})
    assert len(h) == 2


def test_headers_eq_equal():
    h1 = Headers({"Content-Type": "text/html"})
    h2 = Headers({"Content-Type": "text/html"})
    assert h1 == h2


def test_headers_eq_different():
    h1 = Headers({"Content-Type": "text/html"})
    h2 = Headers({"Content-Type": "application/json"})
    assert h1 != h2


def test_headers_eq_dict():
    h = Headers({"Content-Type": "text/html"})
    assert h == {"Content-Type": "text/html"}


def test_headers_eq_invalid():
    h = Headers({"Content-Type": "text/html"})
    # __eq__ catches ValueError, but an integer raises TypeError when iterated
    # so comparing with a non-iterable non-headers raises TypeError
    with pytest.raises(TypeError):
        _ = h == 42


def test_headers_repr_no_duplicates():
    h = Headers({"Content-Type": "text/html"})
    r = repr(h)
    assert "Headers(" in r


def test_headers_repr_with_duplicates():
    h = Headers([("X-Header", "val1"), ("X-Header", "val2")])
    r = repr(h)
    assert "Headers(" in r


def test_headers_repr_sensitive():
    h = Headers({"Authorization": "Bearer secret"})
    r = repr(h)
    assert "secret" not in r
    assert "[secure]" in r


# ── Request ───────────────────────────────────────────────────────────────────

def test_request_init_basic():
    req = Request("GET", "https://example.com")
    assert req.method == "GET"
    assert str(req.url) == "https://example.com"


def test_request_init_with_params():
    req = Request("GET", "https://example.com", params={"key": "value"})
    assert "key=value" in str(req.url)


def test_request_init_with_headers():
    req = Request("GET", "https://example.com", headers={"X-Custom": "value"})
    assert req.headers["x-custom"] == "value"


def test_request_init_with_content():
    req = Request("POST", "https://example.com", content=b"hello")
    assert req.content == b"hello"


def test_request_init_with_json():
    req = Request("POST", "https://example.com", json={"key": "value"})
    assert b"key" in req.content


def test_request_init_with_cookies():
    req = Request("GET", "https://example.com", cookies={"session": "abc"})
    assert "cookie" in req.headers


def test_request_init_with_stream():
    stream = ByteStream(b"data")
    req = Request("POST", "https://example.com", stream=stream)
    assert req.stream is stream


def test_request_prepare_host_header():
    req = Request("GET", "https://example.com/path")
    assert "host" in req.headers


def test_request_prepare_content_length_for_post_no_body():
    req = Request("POST", "https://example.com")
    assert req.headers.get("content-length") == "0"


def test_request_content_not_read():
    stream = ByteStream(b"data")
    req = Request("POST", "https://example.com", stream=stream)
    with pytest.raises(RequestNotRead):
        _ = req.content


def test_request_read():
    stream = ByteStream(b"hello world")
    req = Request("POST", "https://example.com", stream=stream)
    content = req.read()
    assert content == b"hello world"
    assert req.content == b"hello world"


def test_request_read_already_read():
    req = Request("POST", "https://example.com", content=b"hello")
    content = req.read()
    assert content == b"hello"


@pytest.mark.anyio
async def test_request_aread():
    stream = ByteStream(b"hello world")
    req = Request("POST", "https://example.com", stream=stream)
    content = await req.aread()
    assert content == b"hello world"


@pytest.mark.anyio
async def test_request_aread_already_read():
    req = Request("POST", "https://example.com", content=b"hello")
    content = await req.aread()
    assert content == b"hello"


def test_request_repr():
    req = Request("GET", "https://example.com")
    r = repr(req)
    assert "Request" in r
    assert "GET" in r
    assert "https://example.com" in r


def test_request_getstate():
    req = Request("GET", "https://example.com", content=b"test")
    state = req.__getstate__()
    assert "extensions" not in state
    assert "stream" not in state
    assert "method" in state


def test_request_setstate():
    req = Request("GET", "https://example.com", content=b"test")
    state = req.__getstate__()
    new_req = Request.__new__(Request)
    new_req.__setstate__(state)
    assert new_req.method == "GET"
    assert new_req.extensions == {}


def test_request_pickle():
    req = Request("POST", "https://example.com", content=b"data")
    pickled = pickle.dumps(req)
    restored = pickle.loads(pickled)
    assert restored.method == "POST"
    assert str(restored.url) == "https://example.com"


# ── Response ──────────────────────────────────────────────────────────────────

def test_response_init_basic():
    resp = Response(200)
    assert resp.status_code == 200


def test_response_init_with_content():
    resp = Response(200, content=b"hello")
    assert resp.content == b"hello"


def test_response_init_with_text():
    resp = Response(200, text="hello")
    assert resp.text == "hello"


def test_response_init_with_html():
    resp = Response(200, html="<h1>Hello</h1>")
    assert b"<h1>Hello</h1>" in resp.content


def test_response_init_with_json():
    resp = Response(200, json={"key": "value"})
    assert resp.json() == {"key": "value"}


def test_response_init_with_stream():
    stream = ByteStream(b"data")
    resp = Response(200, stream=stream)
    assert resp.stream is stream


def test_response_init_with_request():
    req = Request("GET", "https://example.com")
    resp = Response(200, request=req)
    assert resp.request is req


def test_response_init_with_history():
    resp1 = Response(301)
    resp2 = Response(200, history=[resp1])
    assert len(resp2.history) == 1


def test_response_elapsed_not_set():
    resp = Response(200)
    with pytest.raises(RuntimeError):
        _ = resp.elapsed


def test_response_elapsed_setter():
    import datetime
    resp = Response(200)
    resp.elapsed = datetime.timedelta(seconds=1)
    assert resp.elapsed.total_seconds() == 1.0


def test_response_request_not_set():
    resp = Response(200)
    with pytest.raises(RuntimeError):
        _ = resp.request


def test_response_request_setter():
    req = Request("GET", "https://example.com")
    resp = Response(200)
    resp.request = req
    assert resp.request is req


def test_response_http_version_default():
    resp = Response(200)
    assert resp.http_version == "HTTP/1.1"


def test_response_http_version_from_extensions():
    resp = Response(200, extensions={"http_version": b"HTTP/2"})
    assert resp.http_version == "HTTP/2"


def test_response_reason_phrase_from_status():
    resp = Response(200)
    assert resp.reason_phrase == "OK"


def test_response_reason_phrase_from_extensions():
    resp = Response(200, extensions={"reason_phrase": b"All Good"})
    assert resp.reason_phrase == "All Good"


def test_response_url():
    req = Request("GET", "https://example.com")
    resp = Response(200, request=req)
    assert str(resp.url) == "https://example.com"


def test_response_content_not_read():
    stream = ByteStream(b"data")
    resp = Response(200, stream=stream)
    with pytest.raises(ResponseNotRead):
        _ = resp.content


def test_response_text():
    resp = Response(200, text="hello world")
    assert resp.text == "hello world"


def test_response_text_empty():
    resp = Response(200, content=b"")
    assert resp.text == ""


def test_response_text_cached():
    resp = Response(200, text="hello")
    _ = resp.text
    assert resp.text == "hello"


def test_response_encoding_default():
    resp = Response(200, content=b"hello")
    assert resp.encoding is not None


def test_response_encoding_from_content_type():
    resp = Response(200, content=b"hello", headers={"Content-Type": "text/html; charset=utf-8"})
    assert resp.encoding == "utf-8"


def test_response_encoding_setter():
    resp = Response(200, content=b"hello")
    resp.encoding = "latin-1"
    assert resp.encoding == "latin-1"


def test_response_encoding_setter_after_text_raises():
    resp = Response(200, text="hello")
    _ = resp.text
    with pytest.raises(ValueError):
        resp.encoding = "latin-1"


def test_response_charset_encoding_no_content_type():
    resp = Response(200)
    assert resp.charset_encoding is None


def test_response_charset_encoding_with_charset():
    resp = Response(200, headers={"Content-Type": "text/html; charset=iso-8859-1"})
    assert resp.charset_encoding == "iso-8859-1"


def test_response_is_informational():
    assert Response(100).is_informational is True
    assert Response(200).is_informational is False


def test_response_is_success():
    assert Response(200).is_success is True
    assert Response(400).is_success is False


def test_response_is_redirect():
    assert Response(301).is_redirect is True
    assert Response(200).is_redirect is False


def test_response_is_client_error():
    assert Response(404).is_client_error is True
    assert Response(200).is_client_error is False


def test_response_is_server_error():
    assert Response(500).is_server_error is True
    assert Response(200).is_server_error is False


def test_response_is_error():
    assert Response(404).is_error is True
    assert Response(500).is_error is True
    assert Response(200).is_error is False


def test_response_has_redirect_location_true():
    resp = Response(301, headers={"Location": "https://example.com/new"})
    assert resp.has_redirect_location is True


def test_response_has_redirect_location_false_no_location():
    resp = Response(301)
    assert resp.has_redirect_location is False


def test_response_has_redirect_location_not_redirect():
    resp = Response(200, headers={"Location": "https://example.com/new"})
    assert resp.has_redirect_location is False


def test_response_raise_for_status_success():
    req = Request("GET", "https://example.com")
    resp = Response(200, request=req)
    result = resp.raise_for_status()
    assert result is resp


def test_response_raise_for_status_no_request():
    resp = Response(404)
    with pytest.raises(RuntimeError):
        resp.raise_for_status()


def test_response_raise_for_status_client_error():
    req = Request("GET", "https://example.com")
    resp = Response(404, request=req)
    with pytest.raises(HTTPStatusError):
        resp.raise_for_status()


def test_response_raise_for_status_server_error():
    req = Request("GET", "https://example.com")
    resp = Response(500, request=req)
    with pytest.raises(HTTPStatusError):
        resp.raise_for_status()


def test_response_raise_for_status_redirect():
    req = Request("GET", "https://example.com")
    resp = Response(301, headers={"Location": "https://example.com/new"}, request=req)
    with pytest.raises(HTTPStatusError):
        resp.raise_for_status()


def test_response_json():
    resp = Response(200, json={"key": "value"})
    assert resp.json() == {"key": "value"}


def test_response_cookies():
    resp = Response(
        200,
        headers={"Set-Cookie": "session=abc; Path=/"},
        request=Request("GET", "https://example.com"),
    )
    cookies = resp.cookies
    assert "session" in cookies


def test_response_links_no_link_header():
    resp = Response(200)
    assert resp.links == {}


def test_response_links_with_header():
    resp = Response(
        200,
        headers={"Link": '<http://example.com/page2>; rel="next"'},
    )
    links = resp.links
    assert "next" in links


def test_response_num_bytes_downloaded():
    resp = Response(200, content=b"hello")
    assert resp.num_bytes_downloaded == 0


def test_response_repr():
    resp = Response(200)
    assert repr(resp) == "<Response [200 OK]>"


def test_response_getstate():
    resp = Response(200, content=b"hello")
    state = resp.__getstate__()
    assert "extensions" not in state
    assert "stream" not in state


def test_response_setstate():
    resp = Response(200, content=b"hello")
    state = resp.__getstate__()
    new_resp = Response.__new__(Response)
    new_resp.__setstate__(state)
    assert new_resp.status_code == 200
    assert new_resp.is_closed is True
    assert new_resp.extensions == {}


def test_response_pickle():
    resp = Response(200, content=b"hello world")
    pickled = pickle.dumps(resp)
    restored = pickle.loads(pickled)
    assert restored.status_code == 200
    assert restored.content == b"hello world"


def test_response_read():
    stream = ByteStream(b"hello world")
    resp = Response(200, stream=stream)
    content = resp.read()
    assert content == b"hello world"


def test_response_read_already_loaded():
    resp = Response(200, content=b"hello")
    assert resp.read() == b"hello"


def test_response_iter_bytes():
    resp = Response(200, content=b"hello world")
    chunks = list(resp.iter_bytes())
    assert b"".join(chunks) == b"hello world"


def test_response_iter_bytes_with_chunk_size():
    resp = Response(200, content=b"hello world")
    chunks = list(resp.iter_bytes(chunk_size=5))
    assert b"".join(chunks) == b"hello world"


def test_response_iter_text():
    req = Request("GET", "https://example.com")
    resp = Response(200, text="hello world", request=req)
    text = "".join(resp.iter_text())
    assert text == "hello world"


def test_response_iter_lines():
    req = Request("GET", "https://example.com")
    resp = Response(200, text="line1\nline2\nline3", request=req)
    lines = list(resp.iter_lines())
    assert "line1" in lines
    assert "line2" in lines


def test_response_iter_raw():
    stream = ByteStream(b"raw data")
    req = Request("GET", "https://example.com")
    resp = Response(200, stream=stream, request=req)
    chunks = list(resp.iter_raw())
    assert b"".join(chunks) == b"raw data"


def test_response_iter_raw_stream_consumed():
    stream = ByteStream(b"data")
    req = Request("GET", "https://example.com")
    resp = Response(200, stream=stream, request=req)
    resp.is_stream_consumed = True
    with pytest.raises(StreamConsumed):
        list(resp.iter_raw())


def test_response_iter_raw_stream_closed():
    stream = ByteStream(b"data")
    req = Request("GET", "https://example.com")
    resp = Response(200, stream=stream, request=req)
    resp.is_closed = True
    with pytest.raises(StreamClosed):
        list(resp.iter_raw())


def test_response_close():
    stream = ByteStream(b"data")
    req = Request("GET", "https://example.com")
    resp = Response(200, stream=stream, request=req)
    resp.close()
    assert resp.is_closed is True


def test_response_close_already_closed():
    stream = ByteStream(b"data")
    req = Request("GET", "https://example.com")
    resp = Response(200, stream=stream, request=req)
    resp.close()
    resp.close()  # Should not raise


@pytest.mark.anyio
async def test_response_aread():
    stream = ByteStream(b"hello async")
    resp = Response(200, stream=stream)
    content = await resp.aread()
    assert content == b"hello async"


@pytest.mark.anyio
async def test_response_aread_already_loaded():
    resp = Response(200, content=b"hello")
    content = await resp.aread()
    assert content == b"hello"


@pytest.mark.anyio
async def test_response_aiter_bytes():
    resp = Response(200, content=b"hello world")
    chunks = []
    async for chunk in resp.aiter_bytes():
        chunks.append(chunk)
    assert b"".join(chunks) == b"hello world"


@pytest.mark.anyio
async def test_response_aiter_text():
    req = Request("GET", "https://example.com")
    resp = Response(200, text="hello async world", request=req)
    text = ""
    async for chunk in resp.aiter_text():
        text += chunk
    assert text == "hello async world"


@pytest.mark.anyio
async def test_response_aiter_lines():
    req = Request("GET", "https://example.com")
    resp = Response(200, text="line1\nline2\n", request=req)
    lines = []
    async for line in resp.aiter_lines():
        lines.append(line)
    assert "line1" in lines
    assert "line2" in lines


@pytest.mark.anyio
async def test_response_aiter_raw():
    stream = ByteStream(b"raw async data")
    req = Request("GET", "https://example.com")
    resp = Response(200, stream=stream, request=req)
    chunks = []
    async for chunk in resp.aiter_raw():
        chunks.append(chunk)
    assert b"".join(chunks) == b"raw async data"


@pytest.mark.anyio
async def test_response_aiter_raw_stream_consumed():
    stream = ByteStream(b"data")
    req = Request("GET", "https://example.com")
    resp = Response(200, stream=stream, request=req)
    resp.is_stream_consumed = True
    with pytest.raises(StreamConsumed):
        async for _ in resp.aiter_raw():
            pass


@pytest.mark.anyio
async def test_response_aiter_raw_stream_closed():
    stream = ByteStream(b"data")
    req = Request("GET", "https://example.com")
    resp = Response(200, stream=stream, request=req)
    resp.is_closed = True
    with pytest.raises(StreamClosed):
        async for _ in resp.aiter_raw():
            pass


@pytest.mark.anyio
async def test_response_aclose():
    stream = ByteStream(b"data")
    resp = Response(200, stream=stream)
    await resp.aclose()
    assert resp.is_closed is True


@pytest.mark.anyio
async def test_response_aclose_already_closed():
    stream = ByteStream(b"data")
    resp = Response(200, stream=stream)
    await resp.aclose()
    await resp.aclose()  # Should not raise


def test_response_get_content_decoder_identity():
    resp = Response(200, content=b"hello")
    decoder = resp._get_content_decoder()
    from httpx._decoders import IdentityDecoder
    assert isinstance(decoder, IdentityDecoder)


def test_response_get_content_decoder_gzip():
    import gzip
    gzip_data = gzip.compress(b"hello")
    stream = ByteStream(gzip_data)
    resp = Response(200, stream=stream, headers={"Content-Encoding": "gzip"})
    decoder = resp._get_content_decoder()
    from httpx._decoders import GZipDecoder
    assert isinstance(decoder, GZipDecoder)


def test_response_get_content_decoder_multiple():
    stream = ByteStream(b"hello")
    resp = Response(200, stream=stream, headers={"Content-Encoding": "gzip, deflate"})
    decoder = resp._get_content_decoder()
    from httpx._decoders import MultiDecoder
    assert isinstance(decoder, MultiDecoder)


# ── Cookies ───────────────────────────────────────────────────────────────────

def test_cookies_init_none():
    c = Cookies()
    assert len(c) == 0


def test_cookies_init_dict():
    c = Cookies({"session": "abc"})
    assert c["session"] == "abc"


def test_cookies_init_list():
    c = Cookies([("session", "abc"), ("token", "xyz")])
    assert c["session"] == "abc"
    assert c["token"] == "xyz"


def test_cookies_init_cookies():
    original = Cookies({"session": "abc"})
    copy = Cookies(original)
    assert copy["session"] == "abc"


def test_cookies_init_cookiejar():
    from http.cookiejar import CookieJar
    jar = CookieJar()
    c = Cookies(jar)
    assert c.jar is jar


def test_cookies_set():
    c = Cookies()
    c.set("name", "value", domain="example.com", path="/")
    assert c.get("name") == "value"


def test_cookies_set_and_get():
    c = Cookies()
    c["session"] = "abc"
    assert c["session"] == "abc"


def test_cookies_get_missing():
    c = Cookies()
    assert c.get("missing") is None


def test_cookies_get_with_default():
    c = Cookies()
    assert c.get("missing", default="default") == "default"


def test_cookies_get_with_domain():
    c = Cookies()
    c.set("session", "abc", domain="example.com")
    assert c.get("session", domain="example.com") == "abc"


def test_cookies_get_conflict():
    c = Cookies()
    c.set("session", "abc", domain="example.com")
    c.set("session", "xyz", domain="other.com")
    with pytest.raises(CookieConflict):
        c.get("session")


def test_cookies_delete():
    c = Cookies({"session": "abc"})
    c.delete("session")
    assert c.get("session") is None


def test_cookies_delete_with_domain_and_path():
    c = Cookies()
    c.set("session", "abc", domain="example.com", path="/")
    c.delete("session", domain="example.com", path="/")
    assert c.get("session") is None


def test_cookies_clear():
    c = Cookies({"a": "1", "b": "2"})
    c.clear()
    assert len(c) == 0


def test_cookies_clear_with_domain():
    c = Cookies()
    c.set("session", "abc", domain="example.com", path="/")
    c.clear(domain="example.com")
    assert len(c) == 0


def test_cookies_update():
    c = Cookies({"a": "1"})
    c.update({"b": "2"})
    assert c["a"] == "1"
    assert c["b"] == "2"


def test_cookies_setitem():
    c = Cookies()
    c["session"] = "abc"
    assert c["session"] == "abc"


def test_cookies_getitem_missing():
    c = Cookies()
    with pytest.raises(KeyError):
        _ = c["missing"]


def test_cookies_delitem():
    c = Cookies({"session": "abc"})
    del c["session"]
    assert c.get("session") is None


def test_cookies_len():
    c = Cookies({"a": "1", "b": "2"})
    assert len(c) == 2


def test_cookies_iter():
    c = Cookies({"a": "1", "b": "2"})
    names = list(c)
    assert "a" in names
    assert "b" in names


def test_cookies_bool_true():
    c = Cookies({"a": "1"})
    assert bool(c) is True


def test_cookies_bool_false():
    c = Cookies()
    assert bool(c) is False


def test_cookies_repr():
    c = Cookies()
    c.set("session", "abc", domain="example.com", path="/")
    r = repr(c)
    assert "Cookies" in r


def test_cookies_extract_cookies():
    req = Request("GET", "https://example.com")
    resp = Response(
        200,
        headers={"Set-Cookie": "session=abc; Path=/"},
        request=req,
    )
    c = Cookies()
    c.extract_cookies(resp)
    assert "session" in c


def test_cookies_set_cookie_header():
    c = Cookies()
    c.set("session", "abc")
    req = Request("GET", "https://example.com")
    c.set_cookie_header(req)
    assert "cookie" in req.headers


def test_cookie_compat_request():
    req = Request("GET", "https://example.com")
    compat_req = Cookies._CookieCompatRequest(req)
    compat_req.add_unredirected_header("X-Custom", "value")
    assert req.headers["x-custom"] == "value"


def test_cookie_compat_response_info():
    req = Request("GET", "https://example.com")
    resp = Response(200, headers={"X-Custom": "value"}, request=req)
    compat_resp = Cookies._CookieCompatResponse(resp)
    info = compat_resp.info()
    assert info["X-Custom"] == "value"
