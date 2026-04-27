"""
Unit tests for httpx/_client.py
"""
from __future__ import annotations

import pytest

import httpx
from httpx import Client, AsyncClient, MockTransport, Request, Response, URL
from httpx._client import (
    _is_https_redirect,
    _port_or_default,
    _same_origin,
    BoundSyncStream,
    BoundAsyncStream,
    BaseClient,
    ClientState,
)
from httpx._auth import Auth, BasicAuth
from httpx._config import Timeout, Proxy


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def make_response(status_code: int = 200, headers: dict | None = None) -> Response:
    return Response(status_code, headers=headers or {})


def mock_handler(request: Request) -> Response:
    return make_response(200)


async def async_mock_handler(request: Request) -> Response:
    return make_response(200)


# ---------------------------------------------------------------------------
# _port_or_default
# ---------------------------------------------------------------------------

def test_port_or_default_explicit_port():
    url = URL("http://example.com:8080/")
    assert _port_or_default(url) == 8080


def test_port_or_default_http_default():
    url = URL("http://example.com/")
    assert _port_or_default(url) == 80


def test_port_or_default_https_default():
    url = URL("https://example.com/")
    assert _port_or_default(url) == 443


def test_port_or_default_unknown_scheme():
    url = URL("ftp://example.com/")
    assert _port_or_default(url) is None


# ---------------------------------------------------------------------------
# _is_https_redirect
# ---------------------------------------------------------------------------

def test_is_https_redirect_true():
    url = URL("http://example.com/")
    location = URL("https://example.com/")
    assert _is_https_redirect(url, location) is True


def test_is_https_redirect_different_host():
    url = URL("http://example.com/")
    location = URL("https://other.com/")
    assert _is_https_redirect(url, location) is False


def test_is_https_redirect_not_http_to_https():
    url = URL("https://example.com/")
    location = URL("https://example.com/other")
    assert _is_https_redirect(url, location) is False


def test_is_https_redirect_http_with_explicit_port():
    url = URL("http://example.com:80/")
    location = URL("https://example.com:443/")
    assert _is_https_redirect(url, location) is True


def test_is_https_redirect_non_standard_port():
    url = URL("http://example.com:9000/")
    location = URL("https://example.com/")
    assert _is_https_redirect(url, location) is False


# ---------------------------------------------------------------------------
# _same_origin
# ---------------------------------------------------------------------------

def test_same_origin_true():
    url = URL("http://example.com/path")
    other = URL("http://example.com/other")
    assert _same_origin(url, other) is True


def test_same_origin_different_scheme():
    url = URL("http://example.com/")
    other = URL("https://example.com/")
    assert _same_origin(url, other) is False


def test_same_origin_different_host():
    url = URL("http://example.com/")
    other = URL("http://other.com/")
    assert _same_origin(url, other) is False


def test_same_origin_different_port():
    url = URL("http://example.com:8080/")
    other = URL("http://example.com:9090/")
    assert _same_origin(url, other) is False


# ---------------------------------------------------------------------------
# BoundSyncStream
# ---------------------------------------------------------------------------

class DummySyncStream:
    def __init__(self, chunks: list):
        self._chunks = chunks
        self._closed = False

    def __iter__(self):
        yield from self._chunks

    def close(self):
        self._closed = True


def test_bound_sync_stream_init():
    import datetime as dt
    response = Response(200)
    stream = DummySyncStream([b"hello"])
    bound = BoundSyncStream(stream, response=response, start=0.0)
    assert bound._stream is stream
    assert bound._response is response
    assert bound._start == 0.0


def test_bound_sync_stream_iter():
    response = Response(200)
    stream = DummySyncStream([b"hello", b" world"])
    bound = BoundSyncStream(stream, response=response, start=0.0)
    chunks = list(bound)
    assert chunks == [b"hello", b" world"]


def test_bound_sync_stream_close():
    import datetime
    response = Response(200)
    stream = DummySyncStream([])
    bound = BoundSyncStream(stream, response=response, start=0.0)
    bound.close()
    assert stream._closed is True
    assert response.elapsed is not None
    assert isinstance(response.elapsed, datetime.timedelta)


# ---------------------------------------------------------------------------
# BoundAsyncStream
# ---------------------------------------------------------------------------

class DummyAsyncStream:
    def __init__(self, chunks: list):
        self._chunks = chunks
        self._closed = False

    async def __aiter__(self):
        for chunk in self._chunks:
            yield chunk

    async def aclose(self):
        self._closed = True


@pytest.mark.anyio
async def test_bound_async_stream_init():
    response = Response(200)
    stream = DummyAsyncStream([b"hello"])
    bound = BoundAsyncStream(stream, response=response, start=0.0)
    assert bound._stream is stream
    assert bound._response is response
    assert bound._start == 0.0


@pytest.mark.anyio
async def test_bound_async_stream_aiter():
    response = Response(200)
    stream = DummyAsyncStream([b"hello", b" world"])
    bound = BoundAsyncStream(stream, response=response, start=0.0)
    chunks = []
    async for chunk in bound:
        chunks.append(chunk)
    assert chunks == [b"hello", b" world"]


@pytest.mark.anyio
async def test_bound_async_stream_aclose():
    import datetime
    response = Response(200)
    stream = DummyAsyncStream([])
    bound = BoundAsyncStream(stream, response=response, start=0.0)
    await bound.aclose()
    assert stream._closed is True
    assert response.elapsed is not None
    assert isinstance(response.elapsed, datetime.timedelta)


# ---------------------------------------------------------------------------
# BaseClient / Client init and properties
# ---------------------------------------------------------------------------

def test_base_client_init_defaults():
    client = Client(transport=MockTransport(mock_handler))
    assert client.is_closed is False
    assert client.trust_env is True
    assert str(client.base_url) == ""
    client.close()


def test_base_client_init_with_base_url():
    client = Client(
        base_url="https://example.com/api",
        transport=MockTransport(mock_handler),
    )
    assert str(client.base_url) == "https://example.com/api/"
    client.close()


def test_base_client_is_closed():
    client = Client(transport=MockTransport(mock_handler))
    assert client.is_closed is False
    client.close()
    assert client.is_closed is True


def test_base_client_trust_env():
    client = Client(trust_env=False, transport=MockTransport(mock_handler))
    assert client.trust_env is False
    client.close()


def test_base_client_timeout_property():
    client = Client(timeout=10.0, transport=MockTransport(mock_handler))
    assert isinstance(client.timeout, Timeout)
    client.close()


def test_base_client_timeout_setter():
    client = Client(transport=MockTransport(mock_handler))
    client.timeout = 5.0
    assert client.timeout.read == 5.0
    client.close()


def test_base_client_event_hooks_property():
    request_hooks = []
    response_hooks = []
    client = Client(
        event_hooks={"request": request_hooks, "response": response_hooks},
        transport=MockTransport(mock_handler),
    )
    assert "request" in client.event_hooks
    assert "response" in client.event_hooks
    client.close()


def test_base_client_event_hooks_setter():
    client = Client(transport=MockTransport(mock_handler))
    hook = lambda r: None
    client.event_hooks = {"request": [hook], "response": []}
    assert hook in client.event_hooks["request"]
    client.close()


def test_base_client_auth_property():
    client = Client(auth=("user", "pass"), transport=MockTransport(mock_handler))
    assert isinstance(client.auth, BasicAuth)
    client.close()


def test_base_client_auth_setter():
    client = Client(transport=MockTransport(mock_handler))
    client.auth = ("user", "pass")
    assert isinstance(client.auth, BasicAuth)
    client.close()


def test_base_client_auth_none():
    client = Client(transport=MockTransport(mock_handler))
    assert client.auth is None
    client.close()


def test_base_client_base_url_setter():
    client = Client(transport=MockTransport(mock_handler))
    client.base_url = "https://api.example.com"
    assert "api.example.com" in str(client.base_url)
    client.close()


def test_base_client_headers_property():
    client = Client(transport=MockTransport(mock_handler))
    assert "user-agent" in client.headers
    client.close()


def test_base_client_headers_setter():
    client = Client(transport=MockTransport(mock_handler))
    client.headers = {"X-Custom": "test"}
    assert client.headers["X-Custom"] == "test"
    client.close()


def test_base_client_cookies_property():
    client = Client(cookies={"foo": "bar"}, transport=MockTransport(mock_handler))
    assert client.cookies["foo"] == "bar"
    client.close()


def test_base_client_cookies_setter():
    client = Client(transport=MockTransport(mock_handler))
    client.cookies = {"key": "value"}
    assert client.cookies["key"] == "value"
    client.close()


def test_base_client_params_property():
    client = Client(params={"q": "test"}, transport=MockTransport(mock_handler))
    assert "q" in str(client.params)
    client.close()


def test_base_client_params_setter():
    client = Client(transport=MockTransport(mock_handler))
    client.params = {"page": "1"}
    assert "page" in str(client.params)
    client.close()


# ---------------------------------------------------------------------------
# BaseClient._build_auth
# ---------------------------------------------------------------------------

def test_build_auth_none():
    client = Client(transport=MockTransport(mock_handler))
    result = client._build_auth(None)
    assert result is None
    client.close()


def test_build_auth_tuple():
    client = Client(transport=MockTransport(mock_handler))
    result = client._build_auth(("user", "pass"))
    assert isinstance(result, BasicAuth)
    client.close()


def test_build_auth_callable():
    client = Client(transport=MockTransport(mock_handler))
    func = lambda r: r
    result = client._build_auth(func)
    assert result is not None
    client.close()


def test_build_auth_invalid():
    client = Client(transport=MockTransport(mock_handler))
    with pytest.raises(TypeError):
        client._build_auth(12345)
    client.close()


# ---------------------------------------------------------------------------
# BaseClient._enforce_trailing_slash
# ---------------------------------------------------------------------------

def test_enforce_trailing_slash_already_has_slash():
    client = Client(transport=MockTransport(mock_handler))
    url = URL("https://example.com/api/")
    result = client._enforce_trailing_slash(url)
    assert str(result).endswith("/")
    client.close()


def test_enforce_trailing_slash_adds_slash():
    client = Client(transport=MockTransport(mock_handler))
    url = URL("https://example.com/api")
    result = client._enforce_trailing_slash(url)
    assert str(result).endswith("/")
    client.close()


# ---------------------------------------------------------------------------
# BaseClient._get_proxy_map
# ---------------------------------------------------------------------------

def test_get_proxy_map_no_proxy_no_env():
    client = Client(transport=MockTransport(mock_handler))
    result = client._get_proxy_map(proxy=None, allow_env_proxies=False)
    assert result == {}
    client.close()


def test_get_proxy_map_with_proxy_string():
    client = Client(transport=MockTransport(mock_handler))
    result = client._get_proxy_map(proxy="http://proxy.example.com", allow_env_proxies=False)
    assert "all://" in result
    client.close()


def test_get_proxy_map_with_proxy_object():
    client = Client(transport=MockTransport(mock_handler))
    proxy = Proxy(url="http://proxy.example.com")
    result = client._get_proxy_map(proxy=proxy, allow_env_proxies=False)
    assert "all://" in result
    client.close()


# ---------------------------------------------------------------------------
# BaseClient.build_request
# ---------------------------------------------------------------------------

def test_build_request_basic():
    client = Client(
        base_url="https://example.com",
        transport=MockTransport(mock_handler),
    )
    request = client.build_request("GET", "/path")
    assert request.method == "GET"
    assert "example.com" in str(request.url)
    client.close()


def test_build_request_with_params():
    client = Client(
        base_url="https://example.com",
        transport=MockTransport(mock_handler),
    )
    request = client.build_request("GET", "/search", params={"q": "test"})
    assert "q=test" in str(request.url)
    client.close()


def test_build_request_with_json():
    client = Client(
        base_url="https://example.com",
        transport=MockTransport(mock_handler),
    )
    request = client.build_request("POST", "/data", json={"key": "value"})
    assert request.headers["content-type"] == "application/json"
    client.close()


def test_build_request_with_extensions_timeout():
    client = Client(transport=MockTransport(mock_handler))
    request = client.build_request(
        "GET", "https://example.com/", extensions={"timeout": {"connect": 5.0}}
    )
    assert request.extensions["timeout"] == {"connect": 5.0}
    client.close()


# ---------------------------------------------------------------------------
# BaseClient._merge_url
# ---------------------------------------------------------------------------

def test_merge_url_absolute():
    client = Client(
        base_url="https://example.com/api/",
        transport=MockTransport(mock_handler),
    )
    url = client._merge_url("https://other.com/path")
    assert "other.com" in str(url)
    client.close()


def test_merge_url_relative():
    client = Client(
        base_url="https://example.com/api/",
        transport=MockTransport(mock_handler),
    )
    url = client._merge_url("/users")
    assert "example.com" in str(url)
    assert "users" in str(url)
    client.close()


# ---------------------------------------------------------------------------
# BaseClient._merge_cookies / _merge_headers / _merge_queryparams
# ---------------------------------------------------------------------------

def test_merge_cookies_with_client_cookies():
    client = Client(cookies={"session": "abc"}, transport=MockTransport(mock_handler))
    merged = client._merge_cookies({"extra": "xyz"})
    assert merged is not None
    client.close()


def test_merge_cookies_empty():
    client = Client(transport=MockTransport(mock_handler))
    merged = client._merge_cookies(None)
    assert merged is None
    client.close()


def test_merge_headers():
    client = Client(transport=MockTransport(mock_handler))
    merged = client._merge_headers({"X-Foo": "bar"})
    assert merged is not None
    client.close()


def test_merge_queryparams_with_client_params():
    client = Client(params={"client_param": "1"}, transport=MockTransport(mock_handler))
    merged = client._merge_queryparams({"extra": "2"})
    assert merged is not None
    client.close()


def test_merge_queryparams_empty():
    client = Client(transport=MockTransport(mock_handler))
    merged = client._merge_queryparams(None)
    assert merged is None
    client.close()


# ---------------------------------------------------------------------------
# Client._init_transport / _init_proxy_transport / _transport_for_url
# ---------------------------------------------------------------------------

def test_init_transport_with_custom_transport():
    transport = MockTransport(mock_handler)
    client = Client(transport=transport)
    assert client._transport is transport
    client.close()


def test_init_transport_default():
    from httpx._transports.default import HTTPTransport
    client = Client()
    assert isinstance(client._transport, HTTPTransport)
    client.close()


def test_transport_for_url():
    client = Client(transport=MockTransport(mock_handler))
    transport = client._transport_for_url(URL("https://example.com/"))
    assert transport is client._transport
    client.close()


# ---------------------------------------------------------------------------
# Client.request / send / HTTP methods
# ---------------------------------------------------------------------------

def test_client_get():
    client = Client(
        base_url="https://example.com",
        transport=MockTransport(mock_handler),
    )
    response = client.get("/")
    assert response.status_code == 200
    client.close()


def test_client_options():
    client = Client(
        base_url="https://example.com",
        transport=MockTransport(mock_handler),
    )
    response = client.options("/")
    assert response.status_code == 200
    client.close()


def test_client_head():
    client = Client(
        base_url="https://example.com",
        transport=MockTransport(mock_handler),
    )
    response = client.head("/")
    assert response.status_code == 200
    client.close()


def test_client_post():
    client = Client(
        base_url="https://example.com",
        transport=MockTransport(mock_handler),
    )
    response = client.post("/", json={"key": "value"})
    assert response.status_code == 200
    client.close()


def test_client_put():
    client = Client(
        base_url="https://example.com",
        transport=MockTransport(mock_handler),
    )
    response = client.put("/", json={"key": "value"})
    assert response.status_code == 200
    client.close()


def test_client_patch():
    client = Client(
        base_url="https://example.com",
        transport=MockTransport(mock_handler),
    )
    response = client.patch("/", json={"key": "value"})
    assert response.status_code == 200
    client.close()


def test_client_delete():
    client = Client(
        base_url="https://example.com",
        transport=MockTransport(mock_handler),
    )
    response = client.delete("/")
    assert response.status_code == 200
    client.close()


def test_client_send():
    client = Client(
        base_url="https://example.com",
        transport=MockTransport(mock_handler),
    )
    request = client.build_request("GET", "/test")
    response = client.send(request)
    assert response.status_code == 200
    client.close()


def test_client_send_closed_raises():
    client = Client(transport=MockTransport(mock_handler))
    client.close()
    request = Request("GET", "https://example.com/")
    with pytest.raises(RuntimeError):
        client.send(request)


def test_client_stream():
    client = Client(
        base_url="https://example.com",
        transport=MockTransport(mock_handler),
    )
    with client.stream("GET", "/") as response:
        assert response.status_code == 200
    client.close()


# ---------------------------------------------------------------------------
# Client.close / context manager
# ---------------------------------------------------------------------------

def test_client_close():
    client = Client(transport=MockTransport(mock_handler))
    client.close()
    assert client.is_closed is True


def test_client_context_manager():
    with Client(transport=MockTransport(mock_handler)) as client:
        response = client.get("https://example.com/")
        assert response.status_code == 200
    assert client.is_closed is True


def test_client_context_manager_already_opened():
    client = Client(transport=MockTransport(mock_handler))
    client._state = ClientState.OPENED
    with pytest.raises(RuntimeError):
        client.__enter__()
    client.close()


def test_client_context_manager_already_closed():
    client = Client(transport=MockTransport(mock_handler))
    client.close()
    with pytest.raises(RuntimeError):
        client.__enter__()


def test_client_exit():
    client = Client(transport=MockTransport(mock_handler))
    client.__enter__()
    client.__exit__(None, None, None)
    assert client.is_closed is True


# ---------------------------------------------------------------------------
# Client - redirects
# ---------------------------------------------------------------------------

def test_client_follow_redirects():
    call_count = {"n": 0}

    def redirect_handler(request: Request) -> Response:
        call_count["n"] += 1
        if call_count["n"] == 1:
            return Response(301, headers={"Location": "https://example.com/redirected"})
        return Response(200)

    client = Client(
        transport=MockTransport(redirect_handler),
        follow_redirects=True,
    )
    response = client.get("https://example.com/")
    assert response.status_code == 200
    client.close()


def test_client_too_many_redirects():
    def redirect_handler(request: Request) -> Response:
        return Response(301, headers={"Location": "https://example.com/"})

    client = Client(
        transport=MockTransport(redirect_handler),
        follow_redirects=True,
        max_redirects=3,
    )
    with pytest.raises(httpx.TooManyRedirects):
        client.get("https://example.com/")
    client.close()


def test_client_no_follow_redirects():
    def redirect_handler(request: Request) -> Response:
        return Response(301, headers={"Location": "https://example.com/other"})

    client = Client(transport=MockTransport(redirect_handler), follow_redirects=False)
    response = client.get("https://example.com/")
    assert response.status_code == 301
    assert response.next_request is not None
    client.close()


# ---------------------------------------------------------------------------
# Client - event hooks
# ---------------------------------------------------------------------------

def test_client_request_event_hook():
    called = []

    def request_hook(request: Request) -> None:
        called.append("request")

    def response_hook(response: Response) -> None:
        called.append("response")

    client = Client(
        transport=MockTransport(mock_handler),
        event_hooks={"request": [request_hook], "response": [response_hook]},
    )
    client.get("https://example.com/")
    assert "request" in called
    assert "response" in called
    client.close()


# ---------------------------------------------------------------------------
# AsyncClient
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_async_client_init():
    client = AsyncClient(transport=MockTransport(async_mock_handler))
    assert client.is_closed is False
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_get():
    client = AsyncClient(
        base_url="https://example.com",
        transport=MockTransport(async_mock_handler),
    )
    response = await client.get("/")
    assert response.status_code == 200
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_options():
    client = AsyncClient(
        base_url="https://example.com",
        transport=MockTransport(async_mock_handler),
    )
    response = await client.options("/")
    assert response.status_code == 200
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_head():
    client = AsyncClient(
        base_url="https://example.com",
        transport=MockTransport(async_mock_handler),
    )
    response = await client.head("/")
    assert response.status_code == 200
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_post():
    client = AsyncClient(
        base_url="https://example.com",
        transport=MockTransport(async_mock_handler),
    )
    response = await client.post("/", json={"key": "value"})
    assert response.status_code == 200
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_put():
    client = AsyncClient(
        base_url="https://example.com",
        transport=MockTransport(async_mock_handler),
    )
    response = await client.put("/", json={"key": "value"})
    assert response.status_code == 200
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_patch():
    client = AsyncClient(
        base_url="https://example.com",
        transport=MockTransport(async_mock_handler),
    )
    response = await client.patch("/", json={"key": "value"})
    assert response.status_code == 200
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_delete():
    client = AsyncClient(
        base_url="https://example.com",
        transport=MockTransport(async_mock_handler),
    )
    response = await client.delete("/")
    assert response.status_code == 200
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_send():
    client = AsyncClient(
        base_url="https://example.com",
        transport=MockTransport(async_mock_handler),
    )
    request = client.build_request("GET", "/test")
    response = await client.send(request)
    assert response.status_code == 200
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_send_closed_raises():
    client = AsyncClient(transport=MockTransport(async_mock_handler))
    await client.aclose()
    request = Request("GET", "https://example.com/")
    with pytest.raises(RuntimeError):
        await client.send(request)


@pytest.mark.anyio
async def test_async_client_stream():
    client = AsyncClient(
        base_url="https://example.com",
        transport=MockTransport(async_mock_handler),
    )
    async with client.stream("GET", "/") as response:
        assert response.status_code == 200
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_aclose():
    client = AsyncClient(transport=MockTransport(async_mock_handler))
    await client.aclose()
    assert client.is_closed is True


@pytest.mark.anyio
async def test_async_client_context_manager():
    async with AsyncClient(transport=MockTransport(async_mock_handler)) as client:
        response = await client.get("https://example.com/")
        assert response.status_code == 200
    assert client.is_closed is True


@pytest.mark.anyio
async def test_async_client_context_manager_already_opened():
    client = AsyncClient(transport=MockTransport(async_mock_handler))
    client._state = ClientState.OPENED
    with pytest.raises(RuntimeError):
        await client.__aenter__()
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_context_manager_already_closed():
    client = AsyncClient(transport=MockTransport(async_mock_handler))
    await client.aclose()
    with pytest.raises(RuntimeError):
        await client.__aenter__()


@pytest.mark.anyio
async def test_async_client_aexit():
    client = AsyncClient(transport=MockTransport(async_mock_handler))
    await client.__aenter__()
    await client.__aexit__(None, None, None)
    assert client.is_closed is True


@pytest.mark.anyio
async def test_async_client_follow_redirects():
    call_count = {"n": 0}

    async def redirect_handler(request: Request) -> Response:
        call_count["n"] += 1
        if call_count["n"] == 1:
            return Response(301, headers={"Location": "https://example.com/redirected"})
        return Response(200)

    client = AsyncClient(
        transport=MockTransport(redirect_handler),
        follow_redirects=True,
    )
    response = await client.get("https://example.com/")
    assert response.status_code == 200
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_too_many_redirects():
    async def redirect_handler(request: Request) -> Response:
        return Response(301, headers={"Location": "https://example.com/"})

    client = AsyncClient(
        transport=MockTransport(redirect_handler),
        follow_redirects=True,
        max_redirects=3,
    )
    with pytest.raises(httpx.TooManyRedirects):
        await client.get("https://example.com/")
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_no_follow_redirects():
    async def redirect_handler(request: Request) -> Response:
        return Response(301, headers={"Location": "https://example.com/other"})

    client = AsyncClient(
        transport=MockTransport(redirect_handler),
        follow_redirects=False,
    )
    response = await client.get("https://example.com/")
    assert response.status_code == 301
    assert response.next_request is not None
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_event_hooks():
    called = []

    async def request_hook(request: Request) -> None:
        called.append("request")

    async def response_hook(response: Response) -> None:
        called.append("response")

    client = AsyncClient(
        transport=MockTransport(async_mock_handler),
        event_hooks={"request": [request_hook], "response": [response_hook]},
    )
    await client.get("https://example.com/")
    assert "request" in called
    assert "response" in called
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_init_transport_with_custom():
    transport = MockTransport(async_mock_handler)
    client = AsyncClient(transport=transport)
    assert client._transport is transport
    await client.aclose()


@pytest.mark.anyio
async def test_async_client_transport_for_url():
    client = AsyncClient(transport=MockTransport(async_mock_handler))
    transport = client._transport_for_url(URL("https://example.com/"))
    assert transport is client._transport
    await client.aclose()


# ---------------------------------------------------------------------------
# Client - redirect method/url/headers/stream helpers
# ---------------------------------------------------------------------------

def test_redirect_method_see_other():
    client = Client(transport=MockTransport(mock_handler))
    request = Request("POST", "https://example.com/")
    response = Response(303)
    method = client._redirect_method(request, response)
    assert method == "GET"
    client.close()


def test_redirect_method_found():
    client = Client(transport=MockTransport(mock_handler))
    request = Request("POST", "https://example.com/")
    response = Response(302)
    method = client._redirect_method(request, response)
    assert method == "GET"
    client.close()


def test_redirect_method_moved_permanently_post():
    client = Client(transport=MockTransport(mock_handler))
    request = Request("POST", "https://example.com/")
    response = Response(301)
    method = client._redirect_method(request, response)
    assert method == "GET"
    client.close()


def test_redirect_method_301_head():
    client = Client(transport=MockTransport(mock_handler))
    request = Request("HEAD", "https://example.com/")
    response = Response(301)
    method = client._redirect_method(request, response)
    assert method == "HEAD"
    client.close()


def test_redirect_url_relative():
    client = Client(transport=MockTransport(mock_handler))
    request = Request("GET", "https://example.com/path")
    response = Response(301, headers={"Location": "/other"})
    url = client._redirect_url(request, response)
    assert "example.com" in str(url)
    assert "other" in str(url)
    client.close()


def test_redirect_url_with_fragment():
    client = Client(transport=MockTransport(mock_handler))
    request = Request("GET", "https://example.com/path#section")
    response = Response(301, headers={"Location": "https://example.com/other"})
    url = client._redirect_url(request, response)
    assert "section" in str(url)
    client.close()


def test_redirect_url_absolute_no_host():
    client = Client(transport=MockTransport(mock_handler))
    request = Request("GET", "https://example.com/path")
    # A Location like "https:///other" has scheme but no host
    response = Response(301, headers={"Location": "https:///other"})
    url = client._redirect_url(request, response)
    assert "example.com" in str(url)
    client.close()


def test_redirect_headers_cross_origin_removes_auth():
    client = Client(transport=MockTransport(mock_handler))
    request = Request(
        "GET",
        "http://example.com/",
        headers={"Authorization": "Bearer token"},
    )
    url = URL("http://other.com/")
    headers = client._redirect_headers(request, url, "GET")
    assert "Authorization" not in headers
    client.close()


def test_redirect_headers_https_upgrade_keeps_auth():
    client = Client(transport=MockTransport(mock_handler))
    request = Request(
        "GET",
        "http://example.com/",
        headers={"Authorization": "Bearer token"},
    )
    url = URL("https://example.com/")
    headers = client._redirect_headers(request, url, "GET")
    assert "Authorization" in headers
    client.close()


def test_redirect_headers_method_change_removes_content_headers():
    client = Client(transport=MockTransport(mock_handler))
    request = Request(
        "POST",
        "https://example.com/",
        headers={"Content-Length": "10"},
    )
    url = URL("https://example.com/other")
    headers = client._redirect_headers(request, url, "GET")
    assert "Content-Length" not in headers
    client.close()


def test_redirect_stream_get_method():
    client = Client(transport=MockTransport(mock_handler))
    request = Request("POST", "https://example.com/", content=b"data")
    stream = client._redirect_stream(request, "GET")
    assert stream is None
    client.close()


def test_redirect_stream_same_method():
    client = Client(transport=MockTransport(mock_handler))
    request = Request("POST", "https://example.com/", content=b"data")
    stream = client._redirect_stream(request, "POST")
    assert stream is not None
    client.close()


# ---------------------------------------------------------------------------
# Client with proxy
# ---------------------------------------------------------------------------

def test_client_with_proxy():
    client = Client(
        proxy="http://proxy.example.com:8080",
        transport=MockTransport(mock_handler),
    )
    assert len(client._mounts) > 0
    client.close()


def test_async_client_with_proxy():
    client = AsyncClient(
        proxy="http://proxy.example.com:8080",
        transport=MockTransport(async_mock_handler),
    )
    assert len(client._mounts) > 0


# ---------------------------------------------------------------------------
# Client with mounts
# ---------------------------------------------------------------------------

def test_client_with_mounts():
    other_transport = MockTransport(mock_handler)
    client = Client(
        mounts={"https://api.example.com": other_transport},
        transport=MockTransport(mock_handler),
    )
    transport = client._transport_for_url(URL("https://api.example.com/"))
    assert transport is other_transport
    client.close()


# ---------------------------------------------------------------------------
# _set_timeout
# ---------------------------------------------------------------------------

def test_set_timeout_adds_to_extensions():
    client = Client(transport=MockTransport(mock_handler))
    request = Request("GET", "https://example.com/")
    # extensions starts without 'timeout'
    assert "timeout" not in request.extensions
    client._set_timeout(request)
    assert "timeout" in request.extensions
    client.close()


def test_set_timeout_skips_if_already_present():
    client = Client(transport=MockTransport(mock_handler))
    request = Request("GET", "https://example.com/", extensions={"timeout": {"connect": 1.0}})
    client._set_timeout(request)
    assert request.extensions["timeout"] == {"connect": 1.0}
    client.close()
