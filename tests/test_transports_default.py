from __future__ import annotations

import typing

import httpcore
import pytest
import trio

import httpx
from httpx._transports.default import (
    AsyncHTTPTransport,
    AsyncResponseStream,
    HTTPTransport,
    ResponseStream,
    _load_httpcore_exceptions,
    map_httpcore_exceptions,
)
from httpx._exceptions import (
    ConnectError,
    ConnectTimeout,
    LocalProtocolError,
    NetworkError,
    PoolTimeout,
    ProtocolError,
    ProxyError,
    ReadError,
    ReadTimeout,
    RemoteProtocolError,
    TimeoutException,
    UnsupportedProtocol,
    WriteError,
    WriteTimeout,
)
from httpx._types import AsyncByteStream, SyncByteStream


# --- _load_httpcore_exceptions ---

def test_load_httpcore_exceptions_returns_dict():
    result = _load_httpcore_exceptions()
    assert isinstance(result, dict)
    assert len(result) > 0


def test_load_httpcore_exceptions_maps_connect_timeout():
    result = _load_httpcore_exceptions()
    assert result[httpcore.ConnectTimeout] is ConnectTimeout


def test_load_httpcore_exceptions_maps_read_timeout():
    result = _load_httpcore_exceptions()
    assert result[httpcore.ReadTimeout] is ReadTimeout


def test_load_httpcore_exceptions_maps_write_timeout():
    result = _load_httpcore_exceptions()
    assert result[httpcore.WriteTimeout] is WriteTimeout


def test_load_httpcore_exceptions_maps_network_error():
    result = _load_httpcore_exceptions()
    assert result[httpcore.NetworkError] is NetworkError


# --- map_httpcore_exceptions ---

def test_map_httpcore_exceptions_no_exception():
    with map_httpcore_exceptions():
        pass


def test_map_httpcore_exceptions_maps_connect_timeout():
    with pytest.raises(ConnectTimeout):
        with map_httpcore_exceptions():
            raise httpcore.ConnectTimeout()


def test_map_httpcore_exceptions_maps_read_timeout():
    with pytest.raises(ReadTimeout):
        with map_httpcore_exceptions():
            raise httpcore.ReadTimeout()


def test_map_httpcore_exceptions_maps_write_timeout():
    with pytest.raises(WriteTimeout):
        with map_httpcore_exceptions():
            raise httpcore.WriteTimeout()


def test_map_httpcore_exceptions_maps_pool_timeout():
    with pytest.raises(PoolTimeout):
        with map_httpcore_exceptions():
            raise httpcore.PoolTimeout()


def test_map_httpcore_exceptions_maps_connect_error():
    with pytest.raises(ConnectError):
        with map_httpcore_exceptions():
            raise httpcore.ConnectError()


def test_map_httpcore_exceptions_maps_read_error():
    with pytest.raises(ReadError):
        with map_httpcore_exceptions():
            raise httpcore.ReadError()


def test_map_httpcore_exceptions_maps_write_error():
    with pytest.raises(WriteError):
        with map_httpcore_exceptions():
            raise httpcore.WriteError()


def test_map_httpcore_exceptions_maps_proxy_error():
    with pytest.raises(ProxyError):
        with map_httpcore_exceptions():
            raise httpcore.ProxyError()


def test_map_httpcore_exceptions_maps_unsupported_protocol():
    with pytest.raises(UnsupportedProtocol):
        with map_httpcore_exceptions():
            raise httpcore.UnsupportedProtocol()


def test_map_httpcore_exceptions_maps_protocol_error():
    with pytest.raises(ProtocolError):
        with map_httpcore_exceptions():
            raise httpcore.ProtocolError()


def test_map_httpcore_exceptions_maps_local_protocol_error():
    with pytest.raises(LocalProtocolError):
        with map_httpcore_exceptions():
            raise httpcore.LocalProtocolError()


def test_map_httpcore_exceptions_maps_remote_protocol_error():
    with pytest.raises(RemoteProtocolError):
        with map_httpcore_exceptions():
            raise httpcore.RemoteProtocolError()


def test_map_httpcore_exceptions_maps_network_error():
    with pytest.raises(NetworkError):
        with map_httpcore_exceptions():
            raise httpcore.NetworkError()


def test_map_httpcore_exceptions_maps_timeout_exception():
    with pytest.raises(TimeoutException):
        with map_httpcore_exceptions():
            raise httpcore.TimeoutException()


def test_map_httpcore_exceptions_preserves_exception_message():
    with pytest.raises(ReadTimeout, match="timed out reading"):
        with map_httpcore_exceptions():
            raise httpcore.ReadTimeout("timed out reading")


# --- ResponseStream ---

def test_response_stream_init():
    data = [b"hello", b"world"]
    stream = ResponseStream(data)
    assert stream._httpcore_stream is data


def test_response_stream_iter():
    data = [b"hello", b"world"]
    stream = ResponseStream(data)
    assert list(stream) == [b"hello", b"world"]


def test_response_stream_iter_empty():
    stream = ResponseStream([])
    assert list(stream) == []


def test_response_stream_close_with_close_method():
    class ClosableStream:
        def __init__(self):
            self.closed = False

        def __iter__(self):
            yield b"data"

        def close(self):
            self.closed = True

    closable = ClosableStream()
    stream = ResponseStream(closable)
    stream.close()
    assert closable.closed


def test_response_stream_close_without_close_method():
    data = [b"hello"]
    stream = ResponseStream(data)
    stream.close()  # Should not raise


# --- HTTPTransport ---

def test_http_transport_init_default():
    transport = HTTPTransport()
    assert transport._pool is not None
    transport.close()


def test_http_transport_init_http2():
    transport = HTTPTransport(http2=True)
    assert transport._pool is not None
    transport.close()


def test_http_transport_init_with_http_proxy():
    transport = HTTPTransport(proxy="http://localhost:8080")
    assert transport._pool is not None
    transport.close()


def test_http_transport_init_with_https_proxy():
    transport = HTTPTransport(proxy="https://localhost:8080")
    assert transport._pool is not None
    transport.close()


def test_http_transport_init_with_retries():
    transport = HTTPTransport(retries=3)
    assert transport._pool is not None
    transport.close()


def test_http_transport_context_manager():
    with HTTPTransport() as transport:
        assert transport._pool is not None


def test_http_transport_exit_calls_pool_exit(mocker):
    transport = HTTPTransport()
    mock_exit = mocker.patch.object(transport._pool, "__exit__", return_value=None)
    transport.__exit__(None, None, None)
    mock_exit.assert_called_once_with(None, None, None)
    transport.close()


def test_http_transport_close():
    transport = HTTPTransport()
    transport.close()


def test_http_transport_handle_request(mocker):
    transport = HTTPTransport()

    mock_stream = [b"response body"]
    mock_resp = mocker.MagicMock()
    mock_resp.status = 200
    mock_resp.headers = []
    mock_resp.stream = mock_stream
    mock_resp.extensions = {}

    mocker.patch.object(transport._pool, "handle_request", return_value=mock_resp)

    request = httpx.Request("GET", "http://example.com")
    response = transport.handle_request(request)

    assert response.status_code == 200
    transport.close()


def test_http_transport_handle_request_returns_response_stream(mocker):
    transport = HTTPTransport()

    mock_stream = [b"chunk1", b"chunk2"]
    mock_resp = mocker.MagicMock()
    mock_resp.status = 201
    mock_resp.headers = []
    mock_resp.stream = mock_stream
    mock_resp.extensions = {}

    mocker.patch.object(transport._pool, "handle_request", return_value=mock_resp)

    request = httpx.Request("POST", "http://example.com")
    response = transport.handle_request(request)

    assert response.status_code == 201
    assert isinstance(response.stream, ResponseStream)
    transport.close()


# --- AsyncResponseStream ---

def test_async_response_stream_init():
    async def async_gen():
        yield b"hello"  # pragma: no cover

    gen = async_gen()
    stream = AsyncResponseStream(gen)
    assert stream._httpcore_stream is gen
    trio.run(gen.aclose)


def test_async_response_stream_aiter():
    async def run():
        async def async_gen():
            yield b"hello"
            yield b"world"

        stream = AsyncResponseStream(async_gen())
        result = []
        async for chunk in stream:
            result.append(chunk)
        assert result == [b"hello", b"world"]

    trio.run(run)


def test_async_response_stream_aclose_with_aclose():
    async def run():
        class AsyncClosableStream:
            def __init__(self):
                self.closed = False

            async def __aiter__(self):
                yield b"data"

            async def aclose(self):
                self.closed = True

        closable = AsyncClosableStream()
        stream = AsyncResponseStream(closable)
        await stream.aclose()
        assert closable.closed

    trio.run(run)


def test_async_response_stream_aclose_without_aclose():
    async def run():
        async def async_gen():
            yield b"hello"

        stream = AsyncResponseStream(async_gen())
        await stream.aclose()

    trio.run(run)


# --- AsyncHTTPTransport ---

def test_async_http_transport_init_default():
    async def run():
        transport = AsyncHTTPTransport()
        assert transport._pool is not None
        await transport.aclose()

    trio.run(run)


def test_async_http_transport_init_http2():
    async def run():
        transport = AsyncHTTPTransport(http2=True)
        assert transport._pool is not None
        await transport.aclose()

    trio.run(run)


def test_async_http_transport_init_with_http_proxy():
    async def run():
        transport = AsyncHTTPTransport(proxy="http://localhost:8080")
        assert transport._pool is not None
        await transport.aclose()

    trio.run(run)


def test_async_http_transport_init_with_https_proxy():
    async def run():
        transport = AsyncHTTPTransport(proxy="https://localhost:8080")
        assert transport._pool is not None
        await transport.aclose()

    trio.run(run)


def test_async_http_transport_context_manager():
    async def run():
        async with AsyncHTTPTransport() as transport:
            assert transport._pool is not None

    trio.run(run)


def test_async_http_transport_aclose():
    async def run():
        transport = AsyncHTTPTransport()
        await transport.aclose()

    trio.run(run)


def test_async_http_transport_aexit_calls_pool_aexit(mocker):
    async def run():
        transport = AsyncHTTPTransport()

        async def mock_aexit(*args):
            return None

        mocker.patch.object(transport._pool, "__aexit__", side_effect=mock_aexit)
        await transport.__aexit__(None, None, None)
        transport._pool.__aexit__.assert_called_once_with(None, None, None)
        await transport.aclose()

    trio.run(run)


def test_async_http_transport_handle_async_request(mocker):
    async def run():
        transport = AsyncHTTPTransport()

        class MockAsyncStream:
            async def __aiter__(self):
                yield b""  # pragma: no cover

        mock_resp = mocker.MagicMock()
        mock_resp.status = 200
        mock_resp.headers = []
        mock_resp.stream = MockAsyncStream()
        mock_resp.extensions = {}

        async def mock_handle(*args, **kwargs):
            return mock_resp

        mocker.patch.object(
            transport._pool, "handle_async_request", side_effect=mock_handle
        )

        request = httpx.Request("GET", "http://example.com")
        response = await transport.handle_async_request(request)

        assert response.status_code == 200
        assert isinstance(response.stream, AsyncResponseStream)
        await transport.aclose()

    trio.run(run)


def test_async_http_transport_handle_async_request_status(mocker):
    async def run():
        transport = AsyncHTTPTransport()

        class MockAsyncStream:
            async def __aiter__(self):
                yield b""  # pragma: no cover

        mock_resp = mocker.MagicMock()
        mock_resp.status = 404
        mock_resp.headers = []
        mock_resp.stream = MockAsyncStream()
        mock_resp.extensions = {}

        async def mock_handle(*args, **kwargs):
            return mock_resp

        mocker.patch.object(
            transport._pool, "handle_async_request", side_effect=mock_handle
        )

        request = httpx.Request("GET", "http://example.com")
        response = await transport.handle_async_request(request)

        assert response.status_code == 404
        await transport.aclose()

    trio.run(run)


def test_async_http_transport_init_with_socks5_proxy():
    async def run():
        transport = AsyncHTTPTransport(proxy="socks5://localhost:1080")
        assert isinstance(transport._pool, httpcore.AsyncSOCKSProxy)
        await transport.aclose()

    trio.run(run)


def test_async_http_transport_init_with_socks5h_proxy():
    async def run():
        transport = AsyncHTTPTransport(proxy="socks5h://localhost:1080")
        assert isinstance(transport._pool, httpcore.AsyncSOCKSProxy)
        await transport.aclose()

    trio.run(run)
