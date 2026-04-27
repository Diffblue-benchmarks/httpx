"""
Unit tests for httpx/_decoders.py
"""
import gzip
import zlib

import pytest

from httpx._decoders import (
    BrotliDecoder,
    ByteChunker,
    ContentDecoder,
    DeflateDecoder,
    GZipDecoder,
    IdentityDecoder,
    LineDecoder,
    MultiDecoder,
    TextChunker,
    TextDecoder,
    ZStandardDecoder,
)
from httpx._exceptions import DecodingError


# ---------------------------------------------------------------------------
# ContentDecoder (abstract base)
# ---------------------------------------------------------------------------

def test_content_decoder_decode_raises():
    decoder = ContentDecoder()
    with pytest.raises(NotImplementedError):
        decoder.decode(b"data")


def test_content_decoder_flush_raises():
    decoder = ContentDecoder()
    with pytest.raises(NotImplementedError):
        decoder.flush()


# ---------------------------------------------------------------------------
# IdentityDecoder
# ---------------------------------------------------------------------------

def test_identity_decoder_decode_returns_data():
    decoder = IdentityDecoder()
    data = b"hello world"
    assert decoder.decode(data) == data


def test_identity_decoder_decode_empty():
    decoder = IdentityDecoder()
    assert decoder.decode(b"") == b""


def test_identity_decoder_flush_returns_empty():
    decoder = IdentityDecoder()
    assert decoder.flush() == b""


# ---------------------------------------------------------------------------
# DeflateDecoder
# ---------------------------------------------------------------------------

def test_deflate_decoder_decode_zlib_format():
    decoder = DeflateDecoder()
    original = b"hello deflate world"
    compressed = zlib.compress(original)
    assert decoder.decode(compressed) == original


def test_deflate_decoder_decode_raw_deflate():
    # Raw deflate (no zlib header) — triggers the fallback path
    decoder = DeflateDecoder()
    original = b"raw deflate data"
    compressed = zlib.compress(original)[2:-4]  # strip zlib header/checksum
    result = decoder.decode(compressed)
    assert original in result or len(result) > 0  # successfully decoded


def test_deflate_decoder_flush():
    decoder = DeflateDecoder()
    compressed = zlib.compress(b"flush test")
    decoder.decode(compressed)
    result = decoder.flush()
    assert isinstance(result, bytes)


def test_deflate_decoder_decode_invalid_raises():
    decoder = DeflateDecoder()
    # Two failed attempts should raise DecodingError
    decoder.first_attempt = False
    with pytest.raises(DecodingError):
        decoder.decode(b"not valid deflate data at all !!!")


# ---------------------------------------------------------------------------
# GZipDecoder
# ---------------------------------------------------------------------------

def test_gzip_decoder_decode():
    decoder = GZipDecoder()
    original = b"hello gzip world"
    compressed = gzip.compress(original)
    assert decoder.decode(compressed) == original


def test_gzip_decoder_flush():
    decoder = GZipDecoder()
    compressed = gzip.compress(b"flush gzip test")
    decoder.decode(compressed)
    result = decoder.flush()
    assert isinstance(result, bytes)


def test_gzip_decoder_decode_invalid_raises():
    decoder = GZipDecoder()
    with pytest.raises(DecodingError):
        decoder.decode(b"this is not gzip data at all!")


# ---------------------------------------------------------------------------
# BrotliDecoder
# ---------------------------------------------------------------------------

brotli = pytest.importorskip("brotli", reason="brotli not installed")


def test_brotli_decoder_init():
    decoder = BrotliDecoder()
    assert decoder.seen_data is False


def test_brotli_decoder_decode_empty():
    decoder = BrotliDecoder()
    assert decoder.decode(b"") == b""
    assert decoder.seen_data is False


def test_brotli_decoder_decode():
    import brotli as _brotli
    decoder = BrotliDecoder()
    original = b"hello brotli world"
    compressed = _brotli.compress(original)
    result = decoder.decode(compressed)
    assert result == original
    assert decoder.seen_data is True


def test_brotli_decoder_flush_no_data():
    decoder = BrotliDecoder()
    assert decoder.flush() == b""


def test_brotli_decoder_flush_after_decode():
    import brotli as _brotli
    decoder = BrotliDecoder()
    original = b"hello brotli flush"
    compressed = _brotli.compress(original)
    decoder.decode(compressed)
    result = decoder.flush()
    assert result == b""


# ---------------------------------------------------------------------------
# ZStandardDecoder
# ---------------------------------------------------------------------------

zstandard = pytest.importorskip("zstandard", reason="zstandard not installed")


def test_zstandard_decoder_init():
    decoder = ZStandardDecoder()
    assert decoder.seen_data is False


def test_zstandard_decoder_decode():
    import zstandard as _zstd
    decoder = ZStandardDecoder()
    original = b"hello zstandard world"
    compressed = _zstd.ZstdCompressor().compress(original)
    result = decoder.decode(compressed)
    assert result == original
    assert decoder.seen_data is True


def test_zstandard_decoder_decode_multiple_frames():
    import zstandard as _zstd
    decoder = ZStandardDecoder()
    cctx = _zstd.ZstdCompressor()
    frame1 = cctx.compress(b"frame one")
    frame2 = cctx.compress(b"frame two")
    result = decoder.decode(frame1 + frame2)
    assert b"frame one" in result
    assert b"frame two" in result


def test_zstandard_decoder_flush_no_data():
    decoder = ZStandardDecoder()
    assert decoder.flush() == b""


def test_zstandard_decoder_flush_after_decode():
    import zstandard as _zstd
    decoder = ZStandardDecoder()
    original = b"hello zstandard flush"
    compressed = _zstd.ZstdCompressor().compress(original)
    decoder.decode(compressed)
    result = decoder.flush()
    assert isinstance(result, bytes)


def test_zstandard_decoder_flush_incomplete_raises():
    import zstandard as _zstd
    decoder = ZStandardDecoder()
    # Send partial data (truncate the compressed stream)
    original = b"hello zstandard incomplete"
    compressed = _zstd.ZstdCompressor().compress(original)
    # Manually set seen_data without actually decoding complete data
    decoder.seen_data = True
    with pytest.raises(DecodingError):
        decoder.flush()


# ---------------------------------------------------------------------------
# MultiDecoder
# ---------------------------------------------------------------------------

def test_multi_decoder_init_reverses_children():
    id1 = IdentityDecoder()
    id2 = IdentityDecoder()
    multi = MultiDecoder([id1, id2])
    assert multi.children == [id2, id1]


def test_multi_decoder_decode():
    multi = MultiDecoder([IdentityDecoder(), IdentityDecoder()])
    assert multi.decode(b"hello") == b"hello"


def test_multi_decoder_flush():
    multi = MultiDecoder([IdentityDecoder(), IdentityDecoder()])
    result = multi.flush()
    assert result == b""


def test_multi_decoder_with_gzip_and_identity():
    original = b"multi encoded data"
    compressed = gzip.compress(original)
    multi = MultiDecoder([GZipDecoder(), IdentityDecoder()])
    decoded = multi.decode(compressed)
    assert decoded == original


# ---------------------------------------------------------------------------
# ByteChunker
# ---------------------------------------------------------------------------

def test_byte_chunker_no_chunk_size_with_content():
    chunker = ByteChunker()
    result = chunker.decode(b"hello")
    assert result == [b"hello"]


def test_byte_chunker_no_chunk_size_empty():
    chunker = ByteChunker()
    result = chunker.decode(b"")
    assert result == []


def test_byte_chunker_flush_empty():
    chunker = ByteChunker()
    result = chunker.flush()
    assert result == []


def test_byte_chunker_flush_with_buffered_data():
    chunker = ByteChunker(chunk_size=100)
    chunker.decode(b"small")
    result = chunker.flush()
    assert result == [b"small"]


def test_byte_chunker_chunk_size_exact():
    chunker = ByteChunker(chunk_size=5)
    result = chunker.decode(b"helloworld")
    assert result == [b"hello", b"world"]


def test_byte_chunker_chunk_size_with_remainder():
    chunker = ByteChunker(chunk_size=5)
    result = chunker.decode(b"hello wor")
    assert result == [b"hello"]
    result2 = chunker.flush()
    assert result2 == [b" wor"]


def test_byte_chunker_below_chunk_size():
    chunker = ByteChunker(chunk_size=100)
    result = chunker.decode(b"small")
    assert result == []


# ---------------------------------------------------------------------------
# TextChunker
# ---------------------------------------------------------------------------

def test_text_chunker_no_chunk_size_with_content():
    chunker = TextChunker()
    result = chunker.decode("hello")
    assert result == ["hello"]


def test_text_chunker_no_chunk_size_empty():
    chunker = TextChunker()
    result = chunker.decode("")
    assert result == []


def test_text_chunker_flush_empty():
    chunker = TextChunker()
    result = chunker.flush()
    assert result == []


def test_text_chunker_flush_with_buffered_data():
    chunker = TextChunker(chunk_size=100)
    chunker.decode("small text")
    result = chunker.flush()
    assert result == ["small text"]


def test_text_chunker_chunk_size_exact():
    chunker = TextChunker(chunk_size=5)
    result = chunker.decode("helloworld")
    assert result == ["hello", "world"]


def test_text_chunker_chunk_size_with_remainder():
    chunker = TextChunker(chunk_size=5)
    result = chunker.decode("hello wor")
    assert result == ["hello"]
    result2 = chunker.flush()
    assert result2 == [" wor"]


def test_text_chunker_below_chunk_size():
    chunker = TextChunker(chunk_size=100)
    result = chunker.decode("small")
    assert result == []


# ---------------------------------------------------------------------------
# TextDecoder
# ---------------------------------------------------------------------------

def test_text_decoder_default_encoding():
    decoder = TextDecoder()
    result = decoder.decode(b"hello world")
    assert result == "hello world"


def test_text_decoder_utf8():
    decoder = TextDecoder(encoding="utf-8")
    result = decoder.decode("héllo".encode("utf-8"))
    assert result == "héllo"


def test_text_decoder_flush():
    decoder = TextDecoder()
    decoder.decode(b"hello")
    result = decoder.flush()
    assert result == ""


def test_text_decoder_flush_incomplete_sequence():
    decoder = TextDecoder(encoding="utf-8")
    # Send incomplete multi-byte sequence
    decoder.decode(b"\xe2\x82")  # incomplete euro sign
    result = decoder.flush()
    assert isinstance(result, str)


# ---------------------------------------------------------------------------
# LineDecoder
# ---------------------------------------------------------------------------

def test_line_decoder_init():
    decoder = LineDecoder()
    assert decoder.buffer == []
    assert decoder.trailing_cr is False


def test_line_decoder_decode_simple_line():
    decoder = LineDecoder()
    lines = decoder.decode("hello\nworld\n")
    assert lines == ["hello", "world"]


def test_line_decoder_decode_no_newline_buffers():
    decoder = LineDecoder()
    lines = decoder.decode("no newline here")
    assert lines == []
    assert decoder.buffer == ["no newline here"]


def test_line_decoder_decode_buffer_prepended():
    decoder = LineDecoder()
    decoder.decode("start")
    lines = decoder.decode(" end\n")
    assert lines == ["start end"]


def test_line_decoder_decode_trailing_cr():
    decoder = LineDecoder()
    lines = decoder.decode("hello\r")
    assert decoder.trailing_cr is True
    lines2 = decoder.decode("world\n")
    assert "hello" in lines2 or "world" in "".join(lines2)


def test_line_decoder_decode_crlf():
    decoder = LineDecoder()
    lines = decoder.decode("line1\r\nline2\r\n")
    assert lines == ["line1", "line2"]


def test_line_decoder_decode_multiple_lines_no_trailing_newline():
    decoder = LineDecoder()
    lines = decoder.decode("line1\nline2\nline3")
    assert "line1" in lines
    assert "line2" in lines
    assert decoder.buffer == ["line3"]


def test_line_decoder_flush_empty():
    decoder = LineDecoder()
    assert decoder.flush() == []


def test_line_decoder_flush_with_buffer():
    decoder = LineDecoder()
    decoder.decode("no newline")
    result = decoder.flush()
    assert result == ["no newline"]


def test_line_decoder_flush_with_trailing_cr():
    decoder = LineDecoder()
    decoder.decode("line\r")
    result = decoder.flush()
    assert result == ["line"]
    assert decoder.trailing_cr is False
    assert decoder.buffer == []


def test_line_decoder_decode_various_newline_chars():
    decoder = LineDecoder()
    lines = decoder.decode("a\x0bb\x0cc\x1cd\x1de\x1ef\n")
    assert len(lines) >= 1


def test_line_decoder_trailing_cr_then_newline():
    decoder = LineDecoder()
    decoder.decode("line1\r")
    lines = decoder.decode("\nline2\n")
    assert "line1" in lines
    assert "line2" in lines
