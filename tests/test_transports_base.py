import pytest
import httpx
from httpx._transports.base import AsyncBaseTransport, BaseTransport


class ConcreteTransport(BaseTransport):
    def handle_request(self, request):
        return httpx.Response(200)


class ConcreteAsyncTransport(AsyncBaseTransport):
    async def handle_async_request(self, request):
        return httpx.Response(200)


def test_base_transport_enter_returns_self():
    transport = ConcreteTransport()
    result = transport.__enter__()
    assert result is transport


def test_base_transport_context_manager():
    transport = ConcreteTransport()
    with transport as t:
        assert t is transport


def test_base_transport_exit_calls_close(mocker):
    transport = ConcreteTransport()
    mock_close = mocker.patch.object(transport, "close")
    transport.__exit__(None, None, None)
    mock_close.assert_called_once()


def test_base_transport_close():
    transport = ConcreteTransport()
    transport.close()


def test_base_transport_close_is_noop():
    transport = BaseTransport()
    result = transport.close()
    assert result is None


@pytest.mark.anyio
async def test_async_base_transport_aenter_returns_self():
    transport = ConcreteAsyncTransport()
    result = await transport.__aenter__()
    assert result is transport


@pytest.mark.anyio
async def test_async_base_transport_context_manager():
    transport = ConcreteAsyncTransport()
    async with transport as t:
        assert t is transport


@pytest.mark.anyio
async def test_async_base_transport_aexit_calls_aclose(mocker):
    transport = ConcreteAsyncTransport()
    mock_aclose = mocker.patch.object(transport, "aclose", return_value=None)
    await transport.__aexit__(None, None, None)
    mock_aclose.assert_called_once()


@pytest.mark.anyio
async def test_async_base_transport_aclose():
    transport = ConcreteAsyncTransport()
    await transport.aclose()


@pytest.mark.anyio
async def test_async_base_transport_aclose_is_noop():
    transport = AsyncBaseTransport()
    result = await transport.aclose()
    assert result is None
