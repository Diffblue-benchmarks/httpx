"""
Tests for Client._send_handling_auth covering the multi-step auth flow paths.

Targets lines 953-960 in httpx/_client.py:
  953: response.history = list(history)
  954: response.read()
  955: request = next_request
  956: history.append(response)
  958: except BaseException as exc:
  959:     response.close()
  960:     raise exc
"""
from __future__ import annotations

import typing

import pytest

from httpx import Client, MockTransport, Request, Response
from httpx._auth import Auth


def simple_handler(request: Request) -> Response:
    return Response(200)


class TwoStepAuth(Auth):
    """Auth that performs two round trips: uses first response to form second request."""

    def auth_flow(
        self, request: Request
    ) -> typing.Generator[Request, Response, None]:
        response = yield request
        challenge = response.headers.get("X-Challenge", "default")
        request.headers["X-Auth"] = challenge
        yield request


class ExceptionAfterFirstResponseAuth(Auth):
    """Auth whose sync_auth_flow raises a non-StopIteration exception after receiving first response."""

    def sync_auth_flow(
        self, request: Request
    ) -> typing.Generator[Request, Response, None]:
        yield request
        raise RuntimeError("deliberate auth exception after first response")


def test_send_handling_auth_multi_step_covers_history_and_read():
    """Multi-step auth flow covers lines 953-956 (history, read, next_request, append)."""
    call_count = 0

    def handler(request: Request) -> Response:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return Response(200, headers={"X-Challenge": "secret-token"})
        return Response(201)

    with Client(
        base_url="https://example.com",
        transport=MockTransport(handler),
    ) as client:
        response = client.get("/protected", auth=TwoStepAuth())

    assert call_count == 2
    assert response.status_code == 201


def test_send_handling_auth_multi_step_second_request_uses_first_response():
    """Verify second auth request carries header derived from first response."""
    received_headers: list[dict] = []

    def handler(request: Request) -> Response:
        received_headers.append(dict(request.headers))
        if len(received_headers) == 1:
            return Response(200, headers={"X-Challenge": "my-token"})
        return Response(200)

    with Client(
        base_url="https://example.com",
        transport=MockTransport(handler),
    ) as client:
        client.get("/", auth=TwoStepAuth())

    assert len(received_headers) == 2
    assert received_headers[1].get("x-auth") == "my-token"


def test_send_handling_auth_exception_closes_response():
    """Exception in auth flow after first response covers lines 958-960."""
    with Client(
        base_url="https://example.com",
        transport=MockTransport(simple_handler),
    ) as client:
        with pytest.raises(RuntimeError, match="deliberate auth exception"):
            client.get("/", auth=ExceptionAfterFirstResponseAuth())
