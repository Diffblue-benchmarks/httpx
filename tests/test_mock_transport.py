import pytest
import httpx
from httpx._transports.mock import MockTransport


def sync_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, text="sync ok")


async def async_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, text="async ok")


def test_mock_transport_init():
    transport = MockTransport(sync_handler)
    assert transport.handler is sync_handler


def test_mock_transport_handle_request():
    transport = MockTransport(sync_handler)
    request = httpx.Request("GET", "https://example.com")
    response = transport.handle_request(request)
    assert response.status_code == 200
    assert response.text == "sync ok"


def test_mock_transport_handle_request_returns_response():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, text="created")

    transport = MockTransport(handler)
    request = httpx.Request("POST", "https://example.com", content=b"data")
    response = transport.handle_request(request)
    assert response.status_code == 201


@pytest.mark.anyio
async def test_mock_transport_handle_async_request_with_sync_handler():
    transport = MockTransport(sync_handler)
    request = httpx.Request("GET", "https://example.com")
    response = await transport.handle_async_request(request)
    assert response.status_code == 200
    assert response.text == "sync ok"


@pytest.mark.anyio
async def test_mock_transport_handle_async_request_with_async_handler():
    transport = MockTransport(async_handler)
    request = httpx.Request("GET", "https://example.com")
    response = await transport.handle_async_request(request)
    assert response.status_code == 200
    assert response.text == "async ok"
