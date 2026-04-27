"""Tests for httpx/_transports/asgi.py"""
from __future__ import annotations

import asyncio
import typing

import pytest

import httpx
from httpx._transports.asgi import (
    ASGIResponseStream,
    ASGITransport,
    create_event,
    is_running_trio,
)


# ---------------------------------------------------------------------------
# is_running_trio / create_event
# ---------------------------------------------------------------------------


@pytest.mark.anyio
async def test_is_running_trio_asyncio():
    import sniffio

    current = sniffio.current_async_library()
    if current == "trio":
        assert is_running_trio() is True
    else:
        assert is_running_trio() is False


@pytest.mark.anyio
async def test_create_event_returns_asyncio_event():
    import sniffio

    event = create_event()
    if sniffio.current_async_library() == "trio":
        import trio

        assert isinstance(event, trio.Event)
    else:
        assert isinstance(event, asyncio.Event)


@pytest.mark.anyio
async def test_create_event_can_be_set_and_waited():
    event = create_event()
    assert not event.is_set()
    event.set()
    assert event.is_set()
    await event.wait()  # Should return immediately.


# ---------------------------------------------------------------------------
# ASGIResponseStream
# ---------------------------------------------------------------------------


@pytest.mark.anyio
async def test_asgi_response_stream_init():
    body = [b"hello", b" ", b"world"]
    stream = ASGIResponseStream(body)
    assert stream._body == body


@pytest.mark.anyio
async def test_asgi_response_stream_aiter_joins_chunks():
    body = [b"foo", b"bar"]
    stream = ASGIResponseStream(body)
    chunks = []
    async for chunk in stream:
        chunks.append(chunk)
    assert chunks == [b"foobar"]


@pytest.mark.anyio
async def test_asgi_response_stream_empty_body():
    stream = ASGIResponseStream([])
    chunks = []
    async for chunk in stream:
        chunks.append(chunk)
    assert chunks == [b""]


# ---------------------------------------------------------------------------
# ASGITransport.__init__
# ---------------------------------------------------------------------------


def test_asgi_transport_init_defaults():
    async def app(scope, receive, send):
        pass

    transport = ASGITransport(app=app)
    assert transport.app is app
    assert transport.raise_app_exceptions is True
    assert transport.root_path == ""
    assert transport.client == ("127.0.0.1", 123)


def test_asgi_transport_init_custom():
    async def app(scope, receive, send):
        pass

    transport = ASGITransport(
        app=app,
        raise_app_exceptions=False,
        root_path="/api",
        client=("10.0.0.1", 8080),
    )
    assert transport.raise_app_exceptions is False
    assert transport.root_path == "/api"
    assert transport.client == ("10.0.0.1", 8080)


# ---------------------------------------------------------------------------
# ASGITransport.handle_async_request – helpers
# ---------------------------------------------------------------------------


def _make_app(
    status: int = 200,
    headers: list[tuple[bytes, bytes]] | None = None,
    body: bytes = b"",
) -> typing.Callable:
    """Return a minimal ASGI app that sends a fixed response."""
    if headers is None:
        headers = []

    async def app(scope, receive, send):
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": headers,
            }
        )
        await send(
            {
                "type": "http.response.body",
                "body": body,
                "more_body": False,
            }
        )

    return app


# ---------------------------------------------------------------------------
# handle_async_request – basic round-trip
# ---------------------------------------------------------------------------


@pytest.mark.anyio
async def test_handle_async_request_basic():
    app = _make_app(status=200, body=b"hello")
    async with httpx.AsyncClient(transport=ASGITransport(app=app)) as client:
        response = await client.get("http://testserver/")
    assert response.status_code == 200
    assert response.content == b"hello"


@pytest.mark.anyio
async def test_handle_async_request_with_headers():
    resp_headers = [(b"content-type", b"text/plain")]
    app = _make_app(status=201, headers=resp_headers, body=b"created")
    async with httpx.AsyncClient(transport=ASGITransport(app=app)) as client:
        response = await client.post("http://testserver/items", content=b"data")
    assert response.status_code == 201
    assert response.headers["content-type"] == "text/plain"


@pytest.mark.anyio
async def test_handle_async_request_root_path():
    received_root_path = None

    async def app(scope, receive, send):
        nonlocal received_root_path
        received_root_path = scope["root_path"]
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"", "more_body": False})

    transport = ASGITransport(app=app, root_path="/sub")
    async with httpx.AsyncClient(transport=transport) as client:
        await client.get("http://testserver/")

    assert received_root_path == "/sub"


@pytest.mark.anyio
async def test_handle_async_request_client_ip():
    received_client = None

    async def app(scope, receive, send):
        nonlocal received_client
        received_client = scope["client"]
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"", "more_body": False})

    transport = ASGITransport(app=app, client=("1.2.3.4", 9999))
    async with httpx.AsyncClient(transport=transport) as client:
        await client.get("http://testserver/")

    assert received_client == ("1.2.3.4", 9999)


@pytest.mark.anyio
async def test_handle_async_request_head_method_no_body():
    app = _make_app(status=200, body=b"should not appear")
    async with httpx.AsyncClient(transport=ASGITransport(app=app)) as client:
        response = await client.head("http://testserver/")
    assert response.status_code == 200
    assert response.content == b""


@pytest.mark.anyio
async def test_handle_async_request_post_with_body():
    received_body = b""

    async def app(scope, receive, send):
        nonlocal received_body
        while True:
            message = await receive()
            received_body += message.get("body", b"")
            if not message.get("more_body", False):
                break
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"", "more_body": False})

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport) as client:
        await client.post("http://testserver/", content=b"payload")

    assert received_body == b"payload"


@pytest.mark.anyio
async def test_handle_async_request_streaming_response():
    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"chunk1", "more_body": True})
        await send(
            {"type": "http.response.body", "body": b"chunk2", "more_body": False}
        )

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport) as client:
        response = await client.get("http://testserver/")
    assert response.content == b"chunk1chunk2"


@pytest.mark.anyio
async def test_handle_async_request_raise_app_exceptions_true():
    async def app(scope, receive, send):
        raise RuntimeError("boom")

    transport = ASGITransport(app=app, raise_app_exceptions=True)
    async with httpx.AsyncClient(transport=transport) as client:
        with pytest.raises(RuntimeError, match="boom"):
            await client.get("http://testserver/")


@pytest.mark.anyio
async def test_handle_async_request_raise_app_exceptions_false():
    async def app(scope, receive, send):
        raise RuntimeError("boom")

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport) as client:
        response = await client.get("http://testserver/")
    assert response.status_code == 500


@pytest.mark.anyio
async def test_handle_async_request_receive_disconnect_after_complete():
    """Calling receive() after request is complete should return http.disconnect."""
    disconnect_message = None

    async def app(scope, receive, send):
        nonlocal disconnect_message
        # Exhaust the body.
        while True:
            msg = await receive()
            if not msg.get("more_body", False):
                break
        # Signal response start + body so response_complete is set.
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"", "more_body": False})
        # Now receive again – should get disconnect.
        disconnect_message = await receive()

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport) as client:
        await client.get("http://testserver/")

    assert disconnect_message == {"type": "http.disconnect"}


@pytest.mark.anyio
async def test_handle_async_request_scope_fields():
    captured_scope: dict = {}

    async def app(scope, receive, send):
        captured_scope.update(scope)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"", "more_body": False})

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport) as client:
        await client.get("http://testserver/path?q=1")

    assert captured_scope["type"] == "http"
    assert captured_scope["method"] == "GET"
    assert captured_scope["path"] == "/path"
    assert captured_scope["query_string"] == b"q=1"
    assert captured_scope["http_version"] == "1.1"
