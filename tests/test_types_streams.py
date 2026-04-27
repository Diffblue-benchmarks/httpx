import asyncio
import pytest

from httpx._types import SyncByteStream, AsyncByteStream


def test_sync_byte_stream_iter_raises():
    stream = SyncByteStream()
    gen = iter(stream)
    with pytest.raises(NotImplementedError):
        next(gen)


def test_sync_byte_stream_close():
    stream = SyncByteStream()
    result = stream.close()
    assert result is None


def test_async_byte_stream_aiter_raises():
    stream = AsyncByteStream()

    async def run():
        gen = stream.__aiter__()
        with pytest.raises(NotImplementedError):
            await gen.__anext__()

    asyncio.run(run())


def test_async_byte_stream_aclose():
    stream = AsyncByteStream()

    async def run():
        result = await stream.aclose()
        assert result is None

    asyncio.run(run())
