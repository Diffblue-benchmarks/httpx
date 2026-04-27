from __future__ import annotations

import io
import json
from unittest.mock import MagicMock

import click
import httpcore
import pytest
from click.testing import CliRunner

import httpx
from httpx._main import (
    download_response,
    format_request_headers,
    format_response_headers,
    get_lexer_for_response,
    handle_help,
    main,
    print_help,
    print_request_headers,
    print_response,
    print_response_headers,
    trace,
    validate_auth,
    validate_json,
)


def test_print_help():
    # Should not raise
    print_help()


def test_get_lexer_for_response_json():
    response = httpx.Response(200, headers={"Content-Type": "application/json"}, content=b"{}")
    lexer = get_lexer_for_response(response)
    assert lexer == "JSON"


def test_get_lexer_for_response_html():
    response = httpx.Response(200, headers={"Content-Type": "text/html"}, content=b"<html/>")
    lexer = get_lexer_for_response(response)
    assert isinstance(lexer, str)
    assert len(lexer) > 0


def test_format_request_headers_http1():
    request = httpcore.Request("GET", "http://example.com/path")
    result = format_request_headers(request)
    assert "GET /path HTTP/1.1" in result


def test_format_request_headers_http2():
    request = httpcore.Request("GET", "http://example.com/path")
    result = format_request_headers(request, http2=True)
    assert "GET /path HTTP/2" in result


def test_format_response_headers_with_reason():
    result = format_response_headers(
        b"HTTP/1.1", 200, b"OK", [(b"Content-Type", b"text/html")]
    )
    assert "HTTP/1.1 200 OK" in result
    assert "Content-Type: text/html" in result


def test_format_response_headers_without_reason():
    result = format_response_headers(b"HTTP/1.1", 200, None, [])
    assert "HTTP/1.1 200" in result
    # codes.get_reason_phrase(200) should return "OK"
    assert "OK" in result


def test_format_response_headers_multiple():
    result = format_response_headers(
        b"HTTP/1.1",
        404,
        b"Not Found",
        [(b"Content-Type", b"text/plain"), (b"X-Custom", b"header")],
    )
    assert "HTTP/1.1 404 Not Found" in result
    lines = result.split("\n")
    assert len(lines) == 3


def test_print_request_headers():
    request = httpcore.Request("GET", "http://example.com/")
    # Should not raise
    print_request_headers(request)


def test_print_request_headers_http2():
    request = httpcore.Request("POST", "http://example.com/api")
    # Should not raise
    print_request_headers(request, http2=True)


def test_print_response_headers():
    # Should not raise
    print_response_headers(b"HTTP/1.1", 200, b"OK", [(b"Content-Type", b"text/html")])


def test_print_response_headers_no_reason():
    # Should not raise
    print_response_headers(b"HTTP/1.1", 404, None, [])


def test_print_response_json():
    response = httpx.Response(
        200,
        headers={"Content-Type": "application/json"},
        content=b'{"key": "value"}',
    )
    # Should not raise
    print_response(response)


def test_print_response_text_html():
    response = httpx.Response(
        200,
        headers={"Content-Type": "text/html"},
        content=b"<html><body>hello</body></html>",
    )
    # Should not raise
    print_response(response)


def test_print_response_binary():
    response = httpx.Response(
        200,
        headers={},
        content=b"\x00\x01\x02\x03",
    )
    # Should not raise (no Content-Type -> binary path)
    print_response(response)


def test_trace_connect_started_verbose():
    info = {"host": "example.com"}
    # Should not raise
    trace("connection.connect_tcp.started", info, verbose=True)


def test_trace_connect_started_not_verbose():
    info = {"host": "example.com"}
    # Should not raise - no-op when not verbose
    trace("connection.connect_tcp.started", info, verbose=False)


def test_trace_connect_complete_verbose():
    mock_stream = MagicMock()
    mock_stream.get_extra_info.return_value = ("127.0.0.1", 80)
    info = {"return_value": mock_stream}
    # Should not raise
    trace("connection.connect_tcp.complete", info, verbose=True)


def test_trace_send_request_headers_verbose():
    request = httpcore.Request("GET", "http://example.com/")
    info = {"request": request}
    # Should not raise
    trace("http11.send_request_headers.started", info, verbose=True)


def test_trace_send_request_headers_not_verbose():
    request = httpcore.Request("GET", "http://example.com/")
    info = {"request": request}
    # Should not raise - no-op when not verbose
    trace("http11.send_request_headers.started", info, verbose=False)


def test_trace_receive_response_headers():
    headers = [(b"Content-Type", b"text/html")]
    info = {"return_value": (b"HTTP/1.1", 200, b"OK", headers)}
    # Should not raise
    trace("http11.receive_response_headers.complete", info)


def test_trace_unknown_event():
    # Should not raise
    trace("unknown.event", {}, verbose=True)


def test_download_response():
    mock_response = MagicMock()
    mock_response.headers = httpx.Headers({"Content-Length": "9"})
    mock_response.iter_bytes.return_value = [b"test data"]
    mock_response.num_bytes_downloaded = 9

    buf = io.BytesIO()
    buf.name = "test.bin"
    download_response(mock_response, buf)
    assert buf.getvalue() == b"test data"


def test_download_response_no_content_length():
    mock_response = MagicMock()
    mock_response.headers = httpx.Headers({})
    mock_response.iter_bytes.return_value = [b"chunk1", b"chunk2"]
    mock_response.num_bytes_downloaded = 12

    buf = io.BytesIO()
    buf.name = "output.bin"
    download_response(mock_response, buf)
    assert buf.getvalue() == b"chunk1chunk2"


def test_validate_json_none():
    ctx = MagicMock()
    param = MagicMock()
    result = validate_json(ctx, param, None)
    assert result is None


def test_validate_json_valid():
    ctx = MagicMock()
    param = MagicMock()
    result = validate_json(ctx, param, '{"key": "value"}')
    assert result == {"key": "value"}


def test_validate_json_list():
    ctx = MagicMock()
    param = MagicMock()
    result = validate_json(ctx, param, "[1, 2, 3]")
    assert result == [1, 2, 3]


def test_validate_auth_none():
    ctx = MagicMock()
    param = MagicMock()
    result = validate_auth(ctx, param, (None, None))
    assert result is None


def test_validate_auth_with_credentials():
    ctx = MagicMock()
    param = MagicMock()
    result = validate_auth(ctx, param, ("user", "pass"))
    assert result == ("user", "pass")


def test_handle_help_false():
    ctx = MagicMock()
    ctx.resilient_parsing = False
    param = MagicMock()
    result = handle_help(ctx, param, False)
    assert result is None
    ctx.exit.assert_not_called()


def test_handle_help_resilient_parsing():
    ctx = MagicMock()
    ctx.resilient_parsing = True
    param = MagicMock()
    result = handle_help(ctx, param, True)
    assert result is None
    ctx.exit.assert_not_called()


def test_handle_help_true(mocker):
    ctx = MagicMock()
    ctx.resilient_parsing = False
    param = MagicMock()
    mock_print_help = mocker.patch("httpx._main.print_help")
    handle_help(ctx, param, True)
    mock_print_help.assert_called_once()
    ctx.exit.assert_called_once()


def test_main_successful_get(mocker):
    runner = CliRunner()

    mock_response = MagicMock()
    mock_response.content = b"hello"
    mock_response.is_success = True
    mock_response.headers = httpx.Headers({"Content-Type": "text/plain"})
    mock_response.text = "hello"

    mock_stream_ctx = MagicMock()
    mock_stream_ctx.__enter__.return_value = mock_response
    mock_stream_ctx.__exit__.return_value = False

    mock_client = MagicMock()
    mock_client.stream.return_value = mock_stream_ctx
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False

    mocker.patch("httpx._main.Client", return_value=mock_client)
    mocker.patch("httpx._main.print_response")

    result = runner.invoke(main, ["http://example.com"])
    assert result.exit_code == 0


def test_main_failed_response(mocker):
    runner = CliRunner()

    mock_response = MagicMock()
    mock_response.content = b"not found"
    mock_response.is_success = False
    mock_response.headers = httpx.Headers({})

    mock_stream_ctx = MagicMock()
    mock_stream_ctx.__enter__.return_value = mock_response
    mock_stream_ctx.__exit__.return_value = False

    mock_client = MagicMock()
    mock_client.stream.return_value = mock_stream_ctx
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False

    mocker.patch("httpx._main.Client", return_value=mock_client)

    result = runner.invoke(main, ["http://example.com"])
    assert result.exit_code == 1


def test_main_request_error(mocker):
    runner = CliRunner()

    mock_stream_ctx = MagicMock()
    mock_stream_ctx.__enter__.side_effect = httpx.RequestError("Connection failed")
    mock_stream_ctx.__exit__.return_value = False

    mock_client = MagicMock()
    mock_client.stream.return_value = mock_stream_ctx
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False

    mocker.patch("httpx._main.Client", return_value=mock_client)

    result = runner.invoke(main, ["http://example.com"])
    assert result.exit_code == 1


def test_main_auto_method_post_with_content(mocker):
    runner = CliRunner()

    mock_response = MagicMock()
    mock_response.content = b""
    mock_response.is_success = True

    mock_stream_ctx = MagicMock()
    mock_stream_ctx.__enter__.return_value = mock_response
    mock_stream_ctx.__exit__.return_value = False

    mock_client = MagicMock()
    mock_client.stream.return_value = mock_stream_ctx
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False

    mocker.patch("httpx._main.Client", return_value=mock_client)

    # Should auto-select POST because --content is provided
    result = runner.invoke(main, ["http://example.com", "--content", "body"])
    assert result.exit_code == 0
    call_args = mock_client.stream.call_args
    assert call_args[0][0] == "POST"


def test_main_verbose_request(mocker):
    runner = CliRunner()

    mock_response = MagicMock()
    mock_response.content = b""
    mock_response.is_success = True

    mock_stream_ctx = MagicMock()
    mock_stream_ctx.__enter__.return_value = mock_response
    mock_stream_ctx.__exit__.return_value = False

    mock_client = MagicMock()
    mock_client.stream.return_value = mock_stream_ctx
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False

    mocker.patch("httpx._main.Client", return_value=mock_client)

    result = runner.invoke(main, ["http://example.com", "--verbose"])
    assert result.exit_code == 0


def test_main_with_params_and_headers(mocker):
    runner = CliRunner()

    mock_response = MagicMock()
    mock_response.content = b""
    mock_response.is_success = True

    mock_stream_ctx = MagicMock()
    mock_stream_ctx.__enter__.return_value = mock_response
    mock_stream_ctx.__exit__.return_value = False

    mock_client = MagicMock()
    mock_client.stream.return_value = mock_stream_ctx
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False

    mocker.patch("httpx._main.Client", return_value=mock_client)

    result = runner.invoke(
        main,
        [
            "http://example.com",
            "--params", "q", "search",
            "--headers", "X-Token", "abc",
        ],
    )
    assert result.exit_code == 0
