"""Unit tests for httpx/_content.py"""
from __future__ import annotations

import asyncio
import io
import warnings

import pytest

from httpx._content import (
    AsyncIteratorByteStream,
    ByteStream,
    IteratorByteStream,
    UnattachedStream,
    encode_content,
    encode_html,
    encode_json,
    encode_multipart_data,
    encode_request,
    encode_response,
    encode_text,
    encode_urlencoded_data,
)
from httpx._exceptions import StreamClosed, StreamConsumed


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def collect_sync(stream):
    return list(stream)


async def _collect_async(aiter):
    chunks = []
    async for chunk in aiter:
        chunks.append(chunk)
    return chunks


def collect_async(stream):
    return asyncio.run(_collect_async(stream))


# ---------------------------------------------------------------------------
# ByteStream
# ---------------------------------------------------------------------------


def test_byte_stream_init():
    bs = ByteStream(b"hello")
    assert bs._stream == b"hello"


def test_byte_stream_iter():
    bs = ByteStream(b"hello")
    assert list(bs) == [b"hello"]


def test_byte_stream_aiter():
    bs = ByteStream(b"hello")
    chunks = collect_async(bs)
    assert chunks == [b"hello"]


# ---------------------------------------------------------------------------
# IteratorByteStream
# ---------------------------------------------------------------------------


def test_iterator_byte_stream_init_with_list():
    items = [b"a", b"b"]
    ibs = IteratorByteStream(items)
    assert ibs._stream is items
    assert ibs._is_stream_consumed is False
    assert ibs._is_generator is False


def test_iterator_byte_stream_init_with_generator():
    def gen():
        yield b"x"

    g = gen()
    ibs = IteratorByteStream(g)
    assert ibs._is_generator is True


def test_iterator_byte_stream_iter_list():
    ibs = IteratorByteStream([b"foo", b"bar"])
    assert collect_sync(ibs) == [b"foo", b"bar"]


def test_iterator_byte_stream_iter_generator():
    def gen():
        yield b"one"
        yield b"two"

    ibs = IteratorByteStream(gen())
    assert collect_sync(ibs) == [b"one", b"two"]


def test_iterator_byte_stream_iter_file_like():
    data = b"hello world"
    f = io.BytesIO(data)
    ibs = IteratorByteStream(f)
    chunks = collect_sync(ibs)
    assert b"".join(chunks) == data


def test_iterator_byte_stream_consumed_generator_raises():
    def gen():
        yield b"x"

    ibs = IteratorByteStream(gen())
    collect_sync(ibs)
    with pytest.raises(StreamConsumed):
        collect_sync(ibs)


def test_iterator_byte_stream_consumed_list_does_not_raise():
    ibs = IteratorByteStream([b"a", b"b"])
    collect_sync(ibs)
    # Lists are not generators; iterating again is allowed
    result = collect_sync(ibs)
    assert result == [b"a", b"b"]


# ---------------------------------------------------------------------------
# AsyncIteratorByteStream
# ---------------------------------------------------------------------------


def test_async_iterator_byte_stream_init_with_list():
    async def agen():
        yield b"x"

    g = agen()
    aibs = AsyncIteratorByteStream(g)
    assert aibs._is_generator is True
    assert aibs._is_stream_consumed is False


def test_async_iterator_byte_stream_init_non_generator():
    class MyAsyncIter:
        def __aiter__(self):
            return self

        async def __anext__(self):
            raise StopAsyncIteration

    aibs = AsyncIteratorByteStream(MyAsyncIter())
    assert aibs._is_generator is False


def test_async_iterator_byte_stream_aiter():
    async def agen():
        yield b"one"
        yield b"two"

    aibs = AsyncIteratorByteStream(agen())
    assert collect_async(aibs) == [b"one", b"two"]


def test_async_iterator_byte_stream_consumed_generator_raises():
    async def agen():
        yield b"x"

    aibs = AsyncIteratorByteStream(agen())
    collect_async(aibs)
    with pytest.raises(StreamConsumed):
        collect_async(aibs)


def test_async_iterator_byte_stream_aread_interface():
    class MockAReadStream:
        def __init__(self, data):
            self._data = data
            self._pos = 0

        async def aread(self, n):
            chunk = self._data[self._pos : self._pos + n]
            self._pos += n
            return chunk

    aibs = AsyncIteratorByteStream(MockAReadStream(b"hello"))
    chunks = collect_async(aibs)
    assert b"".join(chunks) == b"hello"


# ---------------------------------------------------------------------------
# UnattachedStream
# ---------------------------------------------------------------------------


def test_unattached_stream_iter_raises():
    stream = UnattachedStream()
    with pytest.raises(StreamClosed):
        list(stream)


def test_unattached_stream_aiter_raises():
    stream = UnattachedStream()

    async def _run():
        async for _ in stream:
            pass

    with pytest.raises(StreamClosed):
        asyncio.run(_run())


# ---------------------------------------------------------------------------
# encode_content
# ---------------------------------------------------------------------------


def test_encode_content_bytes():
    headers, stream = encode_content(b"hello")
    assert headers == {"Content-Length": "5"}
    assert list(stream) == [b"hello"]


def test_encode_content_empty_bytes():
    headers, stream = encode_content(b"")
    assert headers == {}
    assert list(stream) == [b""]


def test_encode_content_str():
    headers, stream = encode_content("hello")
    assert headers == {"Content-Length": "5"}
    assert list(stream) == [b"hello"]


def test_encode_content_iterable():
    headers, stream = encode_content([b"foo", b"bar"])
    assert list(stream) == [b"foo", b"bar"]


def test_encode_content_iterable_transfer_encoding():
    headers, stream = encode_content(iter([b"chunk"]))
    assert "Transfer-Encoding" in headers or "Content-Length" in headers


def test_encode_content_async_iterable():
    async def agen():
        yield b"async"

    headers, stream = encode_content(agen())
    assert headers == {"Transfer-Encoding": "chunked"}
    assert isinstance(stream, AsyncIteratorByteStream)


def test_encode_content_invalid_type():
    with pytest.raises(TypeError):
        encode_content(12345)  # type: ignore


# ---------------------------------------------------------------------------
# encode_urlencoded_data
# ---------------------------------------------------------------------------


def test_encode_urlencoded_data_simple():
    headers, stream = encode_urlencoded_data({"key": "value"})
    assert headers["Content-Type"] == "application/x-www-form-urlencoded"
    body = b"".join(stream)
    assert b"key=value" in body


def test_encode_urlencoded_data_list_value():
    headers, stream = encode_urlencoded_data({"k": ["a", "b"]})
    body = b"".join(stream)
    assert b"k=a" in body
    assert b"k=b" in body


def test_encode_urlencoded_data_tuple_value():
    headers, stream = encode_urlencoded_data({"k": ("x", "y")})
    body = b"".join(stream)
    assert b"k=x" in body
    assert b"k=y" in body


def test_encode_urlencoded_data_content_length():
    headers, stream = encode_urlencoded_data({"a": "1"})
    body = b"".join(stream)
    assert headers["Content-Length"] == str(len(body))


# ---------------------------------------------------------------------------
# encode_multipart_data
# ---------------------------------------------------------------------------


def test_encode_multipart_data_basic():
    headers, stream = encode_multipart_data({"field": "value"}, {}, None)
    assert "Content-Type" in headers
    assert "multipart/form-data" in headers["Content-Type"]


def test_encode_multipart_data_with_boundary():
    headers, stream = encode_multipart_data({}, {}, b"myboundary")
    assert "myboundary" in headers["Content-Type"]


# ---------------------------------------------------------------------------
# encode_text
# ---------------------------------------------------------------------------


def test_encode_text():
    headers, stream = encode_text("hello")
    assert headers["Content-Type"] == "text/plain; charset=utf-8"
    assert headers["Content-Length"] == "5"
    assert list(stream) == [b"hello"]


def test_encode_text_unicode():
    headers, stream = encode_text("héllo")
    body = b"".join(stream)
    assert body == "héllo".encode("utf-8")
    assert headers["Content-Length"] == str(len(body))


# ---------------------------------------------------------------------------
# encode_html
# ---------------------------------------------------------------------------


def test_encode_html():
    headers, stream = encode_html("<p>hi</p>")
    assert headers["Content-Type"] == "text/html; charset=utf-8"
    body = b"".join(stream)
    assert body == b"<p>hi</p>"


def test_encode_html_content_length():
    text = "<div>test</div>"
    headers, stream = encode_html(text)
    body = b"".join(stream)
    assert headers["Content-Length"] == str(len(body))


# ---------------------------------------------------------------------------
# encode_json
# ---------------------------------------------------------------------------


def test_encode_json_dict():
    headers, stream = encode_json({"key": "value"})
    assert headers["Content-Type"] == "application/json"
    body = b"".join(stream)
    assert b'"key"' in body
    assert b'"value"' in body


def test_encode_json_content_length():
    headers, stream = encode_json([1, 2, 3])
    body = b"".join(stream)
    assert headers["Content-Length"] == str(len(body))


def test_encode_json_non_ascii():
    headers, stream = encode_json({"msg": "héllo"})
    body = b"".join(stream)
    assert "héllo" in body.decode("utf-8")


# ---------------------------------------------------------------------------
# encode_request
# ---------------------------------------------------------------------------


def test_encode_request_no_args():
    headers, stream = encode_request()
    assert headers == {}
    assert list(stream) == [b""]


def test_encode_request_with_content_bytes():
    headers, stream = encode_request(content=b"data")
    assert headers["Content-Length"] == "4"


def test_encode_request_with_content_str():
    headers, stream = encode_request(content="hello")
    assert headers["Content-Length"] == "5"


def test_encode_request_with_files():
    headers, stream = encode_request(files={"file": ("name.txt", b"content")})
    assert "multipart/form-data" in headers["Content-Type"]


def test_encode_request_with_data():
    headers, stream = encode_request(data={"key": "val"})
    body = b"".join(stream)
    assert b"key=val" in body


def test_encode_request_with_json():
    headers, stream = encode_request(json={"x": 1})
    assert headers["Content-Type"] == "application/json"


def test_encode_request_data_not_mapping_warns():
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        headers, stream = encode_request(data=b"raw bytes")  # type: ignore
        assert len(w) == 1
        assert issubclass(w[0].category, DeprecationWarning)


# ---------------------------------------------------------------------------
# encode_response
# ---------------------------------------------------------------------------


def test_encode_response_no_args():
    headers, stream = encode_response()
    assert headers == {}
    assert list(stream) == [b""]


def test_encode_response_with_content():
    headers, stream = encode_response(content=b"resp")
    assert headers["Content-Length"] == "4"


def test_encode_response_with_text():
    headers, stream = encode_response(text="hello")
    assert headers["Content-Type"] == "text/plain; charset=utf-8"


def test_encode_response_with_html():
    headers, stream = encode_response(html="<b>hi</b>")
    assert headers["Content-Type"] == "text/html; charset=utf-8"


def test_encode_response_with_json():
    headers, stream = encode_response(json={"a": 1})
    assert headers["Content-Type"] == "application/json"
