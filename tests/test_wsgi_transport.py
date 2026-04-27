import pytest
import httpx
from httpx._transports.wsgi import WSGITransport, WSGIByteStream, _skip_leading_empty_chunks


def simple_app(environ, start_response):
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [b"Hello, World!"]


def app_with_empty_chunks(environ, start_response):
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [b"", b"", b"data"]


def app_with_close(environ, start_response):
    start_response("200 OK", [("Content-Type", "text/plain")])

    class CloseableResult:
        def __init__(self):
            self.closed = False
            self._chunks = iter([b"hello"])

        def __iter__(self):
            return self._chunks

        def close(self):
            self.closed = True

    return CloseableResult()


def app_with_headers(environ, start_response):
    start_response(
        "201 Created",
        [("Content-Type", "application/json"), ("X-Custom", "value")],
    )
    return [b'{"ok": true}']


def app_500(environ, start_response):
    try:
        raise ValueError("boom")
    except ValueError:
        import sys
        exc_info = sys.exc_info()
        start_response("500 Internal Server Error", [], exc_info)
    return [b"error"]


def app_reads_content_type(environ, start_response):
    ct = environ.get("CONTENT_TYPE", "")
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [ct.encode()]


def app_reads_query(environ, start_response):
    qs = environ.get("QUERY_STRING", "")
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [qs.encode()]


# Tests for _skip_leading_empty_chunks

def test_skip_leading_empty_chunks_no_empty():
    result = list(_skip_leading_empty_chunks([b"a", b"b"]))
    assert result == [b"a", b"b"]


def test_skip_leading_empty_chunks_leading_empty():
    result = list(_skip_leading_empty_chunks([b"", b"", b"hello"]))
    assert result == [b"hello"]


def test_skip_leading_empty_chunks_all_empty():
    result = list(_skip_leading_empty_chunks([b"", b""]))
    assert result == []


def test_skip_leading_empty_chunks_empty_input():
    result = list(_skip_leading_empty_chunks([]))
    assert result == []


# Tests for WSGIByteStream

def test_wsgi_byte_stream_iter():
    stream = WSGIByteStream([b"foo", b"bar"])
    assert list(stream) == [b"foo", b"bar"]


def test_wsgi_byte_stream_close_with_close_method():
    class CloseTracker:
        def __init__(self):
            self.closed = False
            self._chunks = iter([b"x"])

        def __iter__(self):
            return self._chunks

        def close(self):
            self.closed = True

    tracker = CloseTracker()
    stream = WSGIByteStream(tracker)
    stream.close()
    assert tracker.closed is True


def test_wsgi_byte_stream_close_without_close_method():
    stream = WSGIByteStream([b"x"])
    stream.close()  # Should not raise


# Tests for WSGITransport.__init__

def test_wsgi_transport_init_defaults():
    transport = WSGITransport(app=simple_app)
    assert transport.app is simple_app
    assert transport.raise_app_exceptions is True
    assert transport.script_name == ""
    assert transport.remote_addr == "127.0.0.1"
    assert transport.wsgi_errors is None


def test_wsgi_transport_init_custom():
    import io
    errors = io.StringIO()
    transport = WSGITransport(
        app=simple_app,
        raise_app_exceptions=False,
        script_name="/sub",
        remote_addr="10.0.0.1",
        wsgi_errors=errors,
    )
    assert transport.raise_app_exceptions is False
    assert transport.script_name == "/sub"
    assert transport.remote_addr == "10.0.0.1"
    assert transport.wsgi_errors is errors


# Tests for WSGITransport.handle_request

def test_handle_request_simple_get():
    transport = WSGITransport(app=simple_app)
    with httpx.Client(transport=transport) as client:
        response = client.get("http://testserver/")
    assert response.status_code == 200
    assert response.text == "Hello, World!"


def test_handle_request_post_with_body():
    def echo_app(environ, start_response):
        length = int(environ.get("CONTENT_LENGTH", 0))
        body = environ["wsgi.input"].read(length)
        start_response("200 OK", [("Content-Type", "text/plain")])
        return [body]

    transport = WSGITransport(app=echo_app)
    with httpx.Client(transport=transport) as client:
        response = client.post("http://testserver/", content=b"hello body")
    assert response.status_code == 200
    assert response.content == b"hello body"


def test_handle_request_with_query_string():
    transport = WSGITransport(app=app_reads_query)
    with httpx.Client(transport=transport) as client:
        response = client.get("http://testserver/?foo=bar&baz=1")
    assert response.status_code == 200
    assert b"foo=bar" in response.content


def test_handle_request_custom_status_and_headers():
    transport = WSGITransport(app=app_with_headers)
    with httpx.Client(transport=transport) as client:
        response = client.get("http://testserver/")
    assert response.status_code == 201
    assert response.headers["x-custom"] == "value"


def test_handle_request_empty_leading_chunks():
    transport = WSGITransport(app=app_with_empty_chunks)
    with httpx.Client(transport=transport) as client:
        response = client.get("http://testserver/")
    assert response.status_code == 200
    assert response.content == b"data"


def test_handle_request_custom_remote_addr():
    def addr_app(environ, start_response):
        addr = environ.get("REMOTE_ADDR", "")
        start_response("200 OK", [("Content-Type", "text/plain")])
        return [addr.encode()]

    transport = WSGITransport(app=addr_app, remote_addr="192.168.1.1")
    with httpx.Client(transport=transport) as client:
        response = client.get("http://testserver/")
    assert response.content == b"192.168.1.1"


def test_handle_request_https_default_port():
    def scheme_app(environ, start_response):
        port = environ.get("SERVER_PORT", "")
        start_response("200 OK", [("Content-Type", "text/plain")])
        return [port.encode()]

    transport = WSGITransport(app=scheme_app)
    with httpx.Client(transport=transport, base_url="https://testserver") as client:
        response = client.get("/")
    assert response.content == b"443"


def test_handle_request_exc_info_raise():
    transport = WSGITransport(app=app_500, raise_app_exceptions=True)
    with httpx.Client(transport=transport) as client:
        with pytest.raises(ValueError, match="boom"):
            client.get("http://testserver/")


def test_handle_request_exc_info_no_raise():
    transport = WSGITransport(app=app_500, raise_app_exceptions=False)
    with httpx.Client(transport=transport) as client:
        response = client.get("http://testserver/")
    assert response.status_code == 500


def test_handle_request_content_type_header():
    transport = WSGITransport(app=app_reads_content_type)
    with httpx.Client(transport=transport) as client:
        response = client.post(
            "http://testserver/",
            content=b"data",
            headers={"content-type": "application/octet-stream"},
        )
    assert b"application/octet-stream" in response.content


def test_handle_request_script_name():
    def script_app(environ, start_response):
        script = environ.get("SCRIPT_NAME", "")
        start_response("200 OK", [("Content-Type", "text/plain")])
        return [script.encode()]

    transport = WSGITransport(app=script_app, script_name="/myapp")
    with httpx.Client(transport=transport) as client:
        response = client.get("http://testserver/")
    assert response.content == b"/myapp"


def test_handle_request_custom_wsgi_errors():
    import io
    errors = io.StringIO()

    def errors_app(environ, start_response):
        environ["wsgi.errors"].write("test error\n")
        start_response("200 OK", [("Content-Type", "text/plain")])
        return [b"ok"]

    transport = WSGITransport(app=errors_app, wsgi_errors=errors)
    with httpx.Client(transport=transport) as client:
        response = client.get("http://testserver/")
    assert response.status_code == 200
    assert "test error" in errors.getvalue()
