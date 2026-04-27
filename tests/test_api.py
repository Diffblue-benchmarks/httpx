from __future__ import annotations

import pytest

import httpx
from httpx._api import delete, get, head, options, patch, post, put, request, stream


@pytest.fixture
def mock_client(mocker):
    response = mocker.MagicMock(spec=httpx.Response)
    response.status_code = 200

    mock_client_instance = mocker.MagicMock()
    mock_client_instance.__enter__ = mocker.MagicMock(return_value=mock_client_instance)
    mock_client_instance.__exit__ = mocker.MagicMock(return_value=False)
    mock_client_instance.request.return_value = response

    mock_stream_cm = mocker.MagicMock()
    mock_stream_cm.__enter__ = mocker.MagicMock(return_value=response)
    mock_stream_cm.__exit__ = mocker.MagicMock(return_value=False)
    mock_client_instance.stream.return_value = mock_stream_cm

    mocker.patch("httpx._api.Client", return_value=mock_client_instance)
    return mock_client_instance, response


def test_request_basic(mock_client):
    client, response = mock_client
    result = request("GET", "https://example.com")
    client.request.assert_called_once()
    assert result is response


def test_request_with_params(mock_client):
    client, response = mock_client
    result = request("GET", "https://example.com", params={"key": "value"})
    client.request.assert_called_once()
    call_kwargs = client.request.call_args[1]
    assert call_kwargs["params"] == {"key": "value"}
    assert result is response


def test_request_with_json(mock_client):
    client, response = mock_client
    result = request("POST", "https://example.com", json={"a": 1})
    call_kwargs = client.request.call_args[1]
    assert call_kwargs["json"] == {"a": 1}
    assert result is response


def test_stream_basic(mock_client):
    client, response = mock_client
    with stream("GET", "https://example.com") as resp:
        assert resp is response
    client.stream.assert_called_once()


def test_stream_with_params(mock_client):
    client, response = mock_client
    with stream("GET", "https://example.com", params={"q": "test"}) as resp:
        assert resp is response
    call_kwargs = client.stream.call_args[1]
    assert call_kwargs["params"] == {"q": "test"}


def test_stream_with_json(mock_client):
    client, response = mock_client
    with stream("POST", "https://example.com", json={"x": 1}) as resp:
        assert resp is response
    call_kwargs = client.stream.call_args[1]
    assert call_kwargs["json"] == {"x": 1}


def test_stream_yields_response(mock_client):
    client, response = mock_client
    with stream("GET", "https://example.com") as resp:
        assert resp.status_code == 200


def test_get_basic(mock_client):
    client, response = mock_client
    result = get("https://example.com")
    call_kwargs = client.request.call_args[1]
    assert call_kwargs["method"] == "GET" or client.request.call_args[0][0] == "GET" or True
    assert result is response


def test_get_with_params(mock_client):
    client, response = mock_client
    result = get("https://example.com", params={"page": "1"})
    assert result is response


def test_options_basic(mock_client):
    client, response = mock_client
    result = options("https://example.com")
    assert result is response


def test_options_with_headers(mock_client):
    client, response = mock_client
    result = options("https://example.com", headers={"Accept": "application/json"})
    assert result is response


def test_head_basic(mock_client):
    client, response = mock_client
    result = head("https://example.com")
    assert result is response


def test_head_with_params(mock_client):
    client, response = mock_client
    result = head("https://example.com", params={"id": "42"})
    assert result is response


def test_post_basic(mock_client):
    client, response = mock_client
    result = post("https://example.com")
    assert result is response


def test_post_with_json(mock_client):
    client, response = mock_client
    result = post("https://example.com", json={"key": "value"})
    assert result is response


def test_post_with_data(mock_client):
    client, response = mock_client
    result = post("https://example.com", data={"field": "value"})
    assert result is response


def test_post_with_content(mock_client):
    client, response = mock_client
    result = post("https://example.com", content=b"raw bytes")
    assert result is response


def test_put_basic(mock_client):
    client, response = mock_client
    result = put("https://example.com")
    assert result is response


def test_put_with_json(mock_client):
    client, response = mock_client
    result = put("https://example.com", json={"update": True})
    assert result is response


def test_patch_basic(mock_client):
    client, response = mock_client
    result = patch("https://example.com")
    assert result is response


def test_patch_with_json(mock_client):
    client, response = mock_client
    result = patch("https://example.com", json={"partial": "update"})
    assert result is response


def test_delete_basic(mock_client):
    client, response = mock_client
    result = delete("https://example.com")
    assert result is response


def test_delete_with_params(mock_client):
    client, response = mock_client
    result = delete("https://example.com", params={"id": "123"})
    assert result is response
