import pytest

import httpx


def test_http_error_init():
    exc = httpx.HTTPError("test error")
    assert str(exc) == "test error"
    assert exc._request is None


def test_http_error_request_property_not_set():
    exc = httpx.HTTPError("test error")
    with pytest.raises(RuntimeError, match="The .request property has not been set."):
        _ = exc.request


def test_http_error_request_setter():
    exc = httpx.HTTPError("test error")
    request = httpx.Request("GET", "https://example.com")
    exc.request = request
    assert exc.request is request


def test_request_error_init_without_request():
    exc = httpx.RequestError("some error")
    assert str(exc) == "some error"
    assert exc._request is None


def test_request_error_init_with_request():
    request = httpx.Request("GET", "https://example.com")
    exc = httpx.RequestError("some error", request=request)
    assert exc._request is request


def test_http_status_error_init():
    request = httpx.Request("GET", "https://example.com")
    response = httpx.Response(404, request=request)
    exc = httpx.HTTPStatusError("not found", request=request, response=response)
    assert str(exc) == "not found"
    assert exc.request is request
    assert exc.response is response


def test_invalid_url_init():
    exc = httpx.InvalidURL("bad url")
    assert str(exc) == "bad url"


def test_cookie_conflict_init():
    exc = httpx.CookieConflict("conflict")
    assert str(exc) == "conflict"


def test_stream_error_init():
    exc = httpx.StreamError("stream error")
    assert str(exc) == "stream error"


def test_stream_consumed_init():
    exc = httpx.StreamConsumed()
    assert "already been streamed" in str(exc)


def test_stream_closed_init():
    exc = httpx.StreamClosed()
    assert "stream has been closed" in str(exc)


def test_response_not_read_init():
    exc = httpx.ResponseNotRead()
    assert "streaming response content" in str(exc)


def test_request_not_read_init():
    exc = httpx.RequestNotRead()
    assert "streaming request content" in str(exc)


def test_request_context_no_exception():
    from httpx._exceptions import request_context

    with request_context():
        pass  # no exception raised


def test_request_context_sets_request_on_exception():
    from httpx._exceptions import request_context

    request = httpx.Request("GET", "https://example.com")
    with pytest.raises(httpx.RequestError) as exc_info:
        with request_context(request=request):
            raise httpx.RequestError("error during request")
    assert exc_info.value.request is request


def test_request_context_raises_without_setting_request():
    from httpx._exceptions import request_context

    with pytest.raises(httpx.RequestError) as exc_info:
        with request_context():
            raise httpx.RequestError("error")
    with pytest.raises(RuntimeError):
        _ = exc_info.value.request


def test_request_context_non_request_error_propagates():
    from httpx._exceptions import request_context

    with pytest.raises(ValueError):
        with request_context():
            raise ValueError("not a request error")
