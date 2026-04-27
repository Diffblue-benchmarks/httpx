"""
Tests for AsyncClient._send_handling_auth covering the multi-step auth flow paths.

Targets lines 1668-1675 in httpx/_client.py:
  1668: response.history = list(history)
  1669: await response.aread()
  1670: request = next_request
  1671: history.append(response)
  1673: except BaseException as exc:
  1674:     await response.aclose()
  1675:     raise exc
"""
from __future__ import annotations

import typing

import pytest

from httpx import AsyncClient, MockTransport, Request, Response
from httpx._auth import Auth


async def simple_handler(request: Request) -> Response:
    return Response(200)


class TwoStepAuth(Auth):
    """Auth that performs two round trips: uses first response to form second request."""

    def auth_flow(
        self, request: Request
    ) -> typing.Generator[Request, Response, None]:
        response = yield request
        # Use challenge from first response to modify second request
        challenge = response.headers.get("X-Challenge", "default")
        request.headers["X-Auth"] = challenge
        yield request


class ExceptionAfterFirstResponseAuth(Auth):
    """Auth that raises a non-StopAsyncIteration exception after receiving first response."""

    async def async_auth_flow(
        self, request: Request
    ) -> typing.AsyncGenerator[Request, Response]:
        yield request
        raise RuntimeError("deliberate auth exception after first response")


@pytest.mark.anyio
async def test_send_handling_auth_multi_step_covers_history_and_read():
    """Multi-step auth flow covers lines 1668-1671 (history, aread, next_request, append)."""
    call_count = 0

    async def handler(request: Request) -> Response:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return Response(200, headers={"X-Challenge": "secret-token"})
        return Response(201)

    async with AsyncClient(
        base_url="https://example.com",
        transport=MockTransport(handler),
    ) as client:
        response = await client.get("/protected", auth=TwoStepAuth())

    assert call_count == 2
    assert response.status_code == 201


@pytest.mark.anyio
async def test_send_handling_auth_multi_step_second_request_uses_first_response():
    """Verify second auth request carries header derived from first response."""
    received_headers: list[dict] = []

    async def handler(request: Request) -> Response:
        received_headers.append(dict(request.headers))
        if len(received_headers) == 1:
            return Response(200, headers={"X-Challenge": "my-token"})
        return Response(200)

    async with AsyncClient(
        base_url="https://example.com",
        transport=MockTransport(handler),
    ) as client:
        await client.get("/", auth=TwoStepAuth())

    assert len(received_headers) == 2
    assert received_headers[1].get("x-auth") == "my-token"


@pytest.mark.anyio
async def test_send_handling_auth_exception_closes_response():
    """Exception in auth flow after first response covers lines 1673-1675."""
    async with AsyncClient(
        base_url="https://example.com",
        transport=MockTransport(simple_handler),
    ) as client:
        with pytest.raises(RuntimeError, match="deliberate auth exception"):
            await client.get("/", auth=ExceptionAfterFirstResponseAuth())
