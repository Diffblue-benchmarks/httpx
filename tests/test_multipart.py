"""Tests for httpx/_multipart.py"""
from __future__ import annotations

import io
import pytest

from httpx._multipart import (
    DataField,
    FileField,
    MultipartStream,
    _format_form_param,
    _guess_content_type,
    get_multipart_boundary_from_content_type,
)


# _format_form_param tests

def test_format_form_param_simple():
    result = _format_form_param("name", "value")
    assert result == b'name="value"'


def test_format_form_param_with_special_chars():
    # Test that double quotes are percent-encoded
    result = _format_form_param("name", 'va"lue')
    assert b'"' not in result.split(b"=", 1)[1][1:-1]


def test_format_form_param_with_backslash():
    result = _format_form_param("name", "va\\lue")
    assert b"\\\\" in result


def test_format_form_param_with_control_chars():
    # control chars should be percent-encoded
    result = _format_form_param("name", "val\x01ue")
    assert b"%01" in result


def test_format_form_param_returns_bytes():
    result = _format_form_param("field", "data")
    assert isinstance(result, bytes)


# _guess_content_type tests

def test_guess_content_type_none():
    assert _guess_content_type(None) is None


def test_guess_content_type_empty():
    assert _guess_content_type("") is None


def test_guess_content_type_known_extension():
    result = _guess_content_type("file.html")
    assert result == "text/html"


def test_guess_content_type_unknown_extension():
    result = _guess_content_type("file.unknownxyz123")
    assert result == "application/octet-stream"


def test_guess_content_type_jpeg():
    result = _guess_content_type("photo.jpg")
    assert result is not None
    assert "image" in result


# get_multipart_boundary_from_content_type tests

def test_get_boundary_none_content_type():
    assert get_multipart_boundary_from_content_type(None) is None


def test_get_boundary_non_multipart():
    assert get_multipart_boundary_from_content_type(b"application/json") is None


def test_get_boundary_multipart_no_boundary():
    result = get_multipart_boundary_from_content_type(b"multipart/form-data")
    assert result is None


def test_get_boundary_multipart_with_boundary():
    result = get_multipart_boundary_from_content_type(
        b"multipart/form-data; boundary=abc123"
    )
    assert result == b"abc123"


def test_get_boundary_multipart_with_quoted_boundary():
    result = get_multipart_boundary_from_content_type(
        b'multipart/form-data; boundary="abc123"'
    )
    assert result == b"abc123"


def test_get_boundary_multipart_case_insensitive():
    result = get_multipart_boundary_from_content_type(
        b"multipart/form-data; BOUNDARY=myboundary"
    )
    assert result == b"myboundary"


# DataField tests

def test_datafield_init_str_value():
    field = DataField(name="key", value="val")
    assert field.name == "key"
    assert field.value == "val"


def test_datafield_init_bytes_value():
    field = DataField(name="key", value=b"bytes")
    assert field.value == b"bytes"


def test_datafield_init_int_value():
    field = DataField(name="key", value=42)
    assert field.value == "42"


def test_datafield_init_float_value():
    field = DataField(name="key", value=3.14)
    assert isinstance(field.value, str)


def test_datafield_init_none_value():
    field = DataField(name="key", value=None)
    # primitive_value_to_str(None) returns ""
    assert isinstance(field.value, str)


def test_datafield_init_invalid_name_type():
    with pytest.raises(TypeError):
        DataField(name=123, value="val")  # type: ignore


def test_datafield_init_invalid_value_type():
    with pytest.raises(TypeError):
        DataField(name="key", value=[1, 2, 3])  # type: ignore


def test_datafield_render_headers():
    field = DataField(name="myfield", value="myval")
    headers = field.render_headers()
    assert b"Content-Disposition: form-data" in headers
    assert b"myfield" in headers
    assert headers.endswith(b"\r\n\r\n")


def test_datafield_render_headers_cached():
    field = DataField(name="key", value="val")
    h1 = field.render_headers()
    h2 = field.render_headers()
    assert h1 is h2


def test_datafield_render_data_str():
    field = DataField(name="key", value="hello")
    data = field.render_data()
    assert data == b"hello"


def test_datafield_render_data_bytes():
    field = DataField(name="key", value=b"hello")
    data = field.render_data()
    assert data == b"hello"


def test_datafield_render_data_cached():
    field = DataField(name="key", value="val")
    d1 = field.render_data()
    d2 = field.render_data()
    assert d1 is d2


def test_datafield_get_length():
    field = DataField(name="key", value="value")
    length = field.get_length()
    assert length == len(field.render_headers()) + len(field.render_data())


def test_datafield_render():
    field = DataField(name="key", value="value")
    chunks = list(field.render())
    assert len(chunks) == 2
    assert chunks[0] == field.render_headers()
    assert chunks[1] == field.render_data()


# FileField tests

def test_filefield_init_with_bytesio():
    content = io.BytesIO(b"file content")
    field = FileField(name="file", value=content)
    assert field.name == "file"
    assert field.file is content


def test_filefield_init_with_tuple_2():
    content = io.BytesIO(b"data")
    field = FileField(name="file", value=("upload.txt", content))
    assert field.filename == "upload.txt"
    assert field.file is content


def test_filefield_init_with_tuple_3():
    content = io.BytesIO(b"data")
    field = FileField(name="file", value=("upload.txt", content, "text/plain"))
    assert field.filename == "upload.txt"
    assert "Content-Type" in field.headers
    assert field.headers["Content-Type"] == "text/plain"


def test_filefield_init_with_tuple_4():
    content = io.BytesIO(b"data")
    field = FileField(
        name="file",
        value=("upload.txt", content, "text/plain", {"X-Custom": "header"}),
    )
    assert field.headers.get("X-Custom") == "header"


def test_filefield_init_with_bytes():
    field = FileField(name="file", value=b"raw bytes")
    assert field.file == b"raw bytes"


def test_filefield_init_with_str():
    field = FileField(name="file", value="text data")
    assert field.file == "text data"


def test_filefield_init_stringio_raises():
    with pytest.raises(TypeError, match="io.BytesIO"):
        FileField(name="file", value=io.StringIO("data"))


def test_filefield_init_text_io_raises():
    with pytest.raises(TypeError, match="binary mode"):
        import tempfile, os
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            fname = f.name
            f.write("data")
        try:
            with open(fname, "r") as tf:
                FileField(name="file", value=tf)
        finally:
            os.unlink(fname)


def test_filefield_content_type_guessed_from_filename():
    content = io.BytesIO(b"data")
    field = FileField(name="file", value=("image.jpg", content))
    assert "Content-Type" in field.headers
    assert "image" in field.headers["Content-Type"]


def test_filefield_content_type_not_set_if_no_filename():
    content = io.BytesIO(b"data")
    field = FileField(name="file", value=(None, content))
    assert "Content-Type" not in field.headers


def test_filefield_content_type_from_existing_header():
    content = io.BytesIO(b"data")
    headers = {"Content-Type": "application/custom"}
    field = FileField(
        name="file",
        value=("file.txt", content, "text/plain", headers),
    )
    # When content-type header already in headers, no overwrite
    assert field.headers["Content-Type"] == "application/custom"


def test_filefield_get_length_bytes():
    field = FileField(name="file", value=b"hello")
    length = field.get_length()
    assert length is not None
    assert length == len(field.render_headers()) + len(b"hello")


def test_filefield_get_length_str():
    field = FileField(name="file", value="hello")
    length = field.get_length()
    assert length is not None
    assert length == len(field.render_headers()) + len(b"hello")


def test_filefield_get_length_bytesio():
    content = io.BytesIO(b"hello world")
    field = FileField(name="file", value=content)
    length = field.get_length()
    assert length is not None
    assert length == len(field.render_headers()) + 11


def test_filefield_get_length_unknown():
    # A file-like that doesn't support seek/tell returns None
    class NoSeekFile:
        def read(self, n=-1):
            return b""
    field = FileField(name="file", value=NoSeekFile())  # type: ignore
    length = field.get_length()
    assert length is None


def test_filefield_render_headers():
    content = io.BytesIO(b"data")
    field = FileField(name="upload", value=("test.txt", content, "text/plain"))
    headers = field.render_headers()
    assert b"Content-Disposition: form-data" in headers
    assert b"upload" in headers
    assert b"test.txt" in headers
    assert b"text/plain" in headers


def test_filefield_render_headers_no_filename():
    content = io.BytesIO(b"data")
    field = FileField(name="upload", value=(None, content))
    headers = field.render_headers()
    assert b"filename" not in headers


def test_filefield_render_data_bytes():
    field = FileField(name="file", value=b"data")
    chunks = list(field.render_data())
    assert b"".join(chunks) == b"data"


def test_filefield_render_data_str():
    field = FileField(name="file", value="data")
    chunks = list(field.render_data())
    assert b"".join(chunks) == b"data"


def test_filefield_render_data_bytesio():
    content = io.BytesIO(b"file content")
    field = FileField(name="file", value=content)
    chunks = list(field.render_data())
    assert b"".join(chunks) == b"file content"


def test_filefield_render_data_seeks_to_zero():
    content = io.BytesIO(b"file content")
    content.seek(5)
    field = FileField(name="file", value=content)
    chunks = list(field.render_data())
    assert b"".join(chunks) == b"file content"


def test_filefield_render():
    content = io.BytesIO(b"hello")
    field = FileField(name="file", value=("test.txt", content))
    chunks = list(field.render())
    assert len(chunks) >= 2
    combined = b"".join(chunks)
    assert b"Content-Disposition" in combined
    assert b"hello" in combined


# MultipartStream tests

def test_multipartstream_init():
    stream = MultipartStream(data={"key": "val"}, files={})
    assert stream.boundary is not None
    assert b"multipart/form-data" in stream.content_type.encode()


def test_multipartstream_init_custom_boundary():
    stream = MultipartStream(data={}, files={}, boundary=b"myboundary")
    assert stream.boundary == b"myboundary"
    assert "myboundary" in stream.content_type


def test_multipartstream_iter_fields_data():
    stream = MultipartStream(data={"key": "val"}, files={})
    assert len(stream.fields) == 1
    assert isinstance(stream.fields[0], DataField)


def test_multipartstream_iter_fields_data_list():
    stream = MultipartStream(data={"key": ["a", "b"]}, files={})
    assert len(stream.fields) == 2


def test_multipartstream_iter_fields_files():
    stream = MultipartStream(
        data={},
        files={"upload": ("file.txt", io.BytesIO(b"data"), "text/plain")},
    )
    assert len(stream.fields) == 1
    assert isinstance(stream.fields[0], FileField)


def test_multipartstream_iter_fields_files_list():
    files = [
        ("f1", ("a.txt", io.BytesIO(b"data1"))),
        ("f2", ("b.txt", io.BytesIO(b"data2"))),
    ]
    stream = MultipartStream(data={}, files=files)
    assert len(stream.fields) == 2


def test_multipartstream_iter_chunks():
    stream = MultipartStream(data={"key": "val"}, files={}, boundary=b"testboundary")
    chunks = list(stream.iter_chunks())
    combined = b"".join(chunks)
    assert b"--testboundary" in combined
    assert b"--testboundary--" in combined


def test_multipartstream_get_content_length():
    stream = MultipartStream(data={"key": "val"}, files={}, boundary=b"testboundary")
    length = stream.get_content_length()
    assert length is not None
    actual = sum(len(c) for c in stream.iter_chunks())
    assert length == actual


def test_multipartstream_get_content_length_unknown():
    class NoSeekFile:
        def read(self, n=-1):
            return b""
    stream = MultipartStream(
        data={},
        files={"file": NoSeekFile()},  # type: ignore
        boundary=b"boundary",
    )
    assert stream.get_content_length() is None


def test_multipartstream_get_headers_with_length():
    stream = MultipartStream(data={"key": "val"}, files={}, boundary=b"testboundary")
    headers = stream.get_headers()
    assert "Content-Length" in headers
    assert "Content-Type" in headers


def test_multipartstream_get_headers_chunked():
    class NoSeekFile:
        def read(self, n=-1):
            return b""
    stream = MultipartStream(
        data={},
        files={"file": NoSeekFile()},  # type: ignore
        boundary=b"boundary",
    )
    headers = stream.get_headers()
    assert headers.get("Transfer-Encoding") == "chunked"


def test_multipartstream_iter():
    stream = MultipartStream(data={"k": "v"}, files={}, boundary=b"bound")
    chunks = list(stream)
    assert len(chunks) > 0
    combined = b"".join(chunks)
    assert b"--bound" in combined


@pytest.mark.anyio
async def test_multipartstream_aiter():
    stream = MultipartStream(data={"k": "v"}, files={}, boundary=b"bound")
    chunks = []
    async for chunk in stream:
        chunks.append(chunk)
    assert len(chunks) > 0
    combined = b"".join(chunks)
    assert b"--bound" in combined
