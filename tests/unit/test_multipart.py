import pytest
from starlette.requests import Request

from support_ai.errors import ApiError
from support_ai.media import parse_upload

pytestmark = [pytest.mark.m06, pytest.mark.unit, pytest.mark.asyncio]

BOUNDARY = b"fixture-boundary"


def part(name, body, filename=None):
    disposition = b'Content-Disposition: form-data; name="' + name + b'"'
    extra = (
        b"" if filename is None else b'; filename="' + filename + b'"\r\nContent-Type: audio/wav'
    )
    return b"--" + BOUNDARY + b"\r\n" + disposition + extra + b"\r\n\r\n" + body + b"\r\n"


def upload_request(*parts, incomplete=False):
    body = b"".join(parts) + (b"" if incomplete else b"--" + BOUNDARY + b"--\r\n")
    chunks = iter(body[index : index + 7] for index in range(0, len(body), 7))

    async def receive():
        chunk = next(chunks, None)
        return {"type": "http.request", "body": chunk or b"", "more_body": chunk is not None}

    return Request(
        {
            "type": "http",
            "headers": [(b"content-type", b"multipart/form-data; boundary=" + BOUNDARY)],
        },
        receive,
    )


async def test_chunked_multipart_is_bounded():
    request = upload_request(
        part(b"recorded_at", b"2026-11-27T12:00:00Z"),
        part(b"audio", b"fixture", b"../synthetic.wav"),
    )
    async with parse_upload(request, max_audio_bytes=32) as upload:
        assert upload.stream.read() == b"fixture"
        assert upload.filename == "synthetic.wav"
        assert upload.size == 7
        assert upload.metadata["recorded_at"] == "2026-11-27T12:00:00Z"
    assert upload.stream.closed


@pytest.mark.parametrize(
    ("request_parts", "incomplete", "status"),
    [
        ((part(b"audio", b"a" * 33, b"file.wav"),), False, 413),
        ((part(b"audio", b"a", b"file.wav"), part(b"audio", b"b", b"copy.wav")), False, 400),
        ((part(b"unexpected", b"a"),), False, 400),
        ((part(b"audio", b"a", b"file.wav"),), True, 400),
    ],
)
async def test_bad_multipart(request_parts, incomplete, status):
    with pytest.raises(ApiError) as caught:
        async with parse_upload(
            upload_request(*request_parts, incomplete=incomplete),
            max_audio_bytes=32,
        ):
            pytest.fail("Accepted invalid multipart.")
    assert caught.value.status == status


async def test_disconnect_closes_spool(monkeypatch):
    import tempfile

    import support_ai.media as media

    spool = tempfile.SpooledTemporaryFile(max_size=16, mode="w+b")
    monkeypatch.setattr(media, "SpooledTemporaryFile", lambda **options: spool)
    frames = iter(
        [
            {
                "type": "http.request",
                "body": part(b"audio", b"x" * 64, b"file.wav")[:-2],
                "more_body": True,
            },
            {"type": "http.disconnect"},
        ]
    )

    async def receive():
        return next(frames)

    request = Request(
        {
            "type": "http",
            "headers": [(b"content-type", b"multipart/form-data; boundary=" + BOUNDARY)],
        },
        receive,
    )
    with pytest.raises(ApiError) as caught:
        async with parse_upload(request, max_audio_bytes=100):
            pytest.fail("Disconnected upload completed.")
    assert caught.value.status == 400 and spool.closed
