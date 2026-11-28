"""Bounded multipart ingestion and local audio format validation."""

import json
import math
import os
import re
import subprocess
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import PurePosixPath
from tempfile import SpooledTemporaryFile
from typing import BinaryIO, cast

import anyio
from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import MultipartParser, parse_options_header
from starlette.requests import ClientDisconnect, Request

from support_ai.errors import ApiError

_MULTIPART_OVERHEAD = 65536
_METADATA_FIELDS = frozenset({"recorded_at", "external_call_id", "customer_id", "scenario"})
_BOUNDARY = re.compile(rb"[A-Za-z0-9'()+_,./:=?-]{1,70}")
_MIME_TYPES = {
    "wav": frozenset({"audio/wav", "audio/x-wav", "audio/wave"}),
    "mp3": frozenset({"audio/mpeg", "audio/mp3"}),
    "ogg": frozenset({"audio/ogg", "application/ogg"}),
    "flac": frozenset({"audio/flac", "audio/x-flac"}),
    "m4a": frozenset({"audio/mp4", "audio/m4a", "audio/x-m4a"}),
}
_CONTAINERS = {"wav": "wav", "mp3": "mp3", "ogg": "ogg", "flac": "flac", "m4a": "mov"}
_CODECS = {
    "wav": frozenset({"pcm_u8", "pcm_s16le", "pcm_s24le", "pcm_s32le", "pcm_f32le", "pcm_f64le"}),
    "mp3": frozenset({"mp3"}),
    "ogg": frozenset({"opus", "vorbis"}),
    "flac": frozenset({"flac"}),
    "m4a": frozenset({"aac"}),
}
_RESPONSE_MIME = {
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "ogg": "audio/ogg",
    "flac": "audio/flac",
    "m4a": "audio/mp4",
}


def _invalid_multipart() -> ApiError:
    return ApiError(
        400, "invalid_multipart", "Exactly one audio part and valid metadata are required."
    )


def _too_large() -> ApiError:
    return ApiError(413, "payload_too_large", "Audio upload exceeds the byte limit.")


def _bad_media() -> ApiError:
    return ApiError(415, "invalid_audio", "Audio format or content is unsupported.")


@dataclass(frozen=True, slots=True)
class ParsedUpload:
    stream: BinaryIO
    filename: str
    content_type: str
    size: int
    metadata: dict[str, str]


class _MultipartUpload:
    def __init__(self, stream: BinaryIO, limit: int) -> None:
        self.stream = stream
        self.limit = limit
        self.size = 0
        self.filename: str | None = None
        self.content_type = ""
        self.metadata: dict[str, str] = {}
        self.ended = False
        self._field = bytearray()
        self._header_value = bytearray()
        self._headers: dict[bytes, bytes] = {}
        self._value = bytearray()
        self._name = ""
        self._header_size = 0

    def parser(self, boundary: bytes) -> MultipartParser:
        return MultipartParser(
            boundary,
            {
                "on_part_begin": self.part_begin,
                "on_header_field": self.header_field,
                "on_header_value": self.header_value,
                "on_header_end": self.header_end,
                "on_headers_finished": self.headers_finished,
                "on_part_data": self.part_data,
                "on_part_end": self.part_end,
                "on_end": self.end,
            },
        )

    def part_begin(self) -> None:
        self._headers.clear()
        self._value.clear()
        self._field.clear()
        self._header_value.clear()
        self._header_size = 0
        self._name = ""

    def _append_header(self, target: bytearray, data: bytes, start: int, end: int) -> None:
        self._header_size += end - start
        if self._header_size > 4096:
            raise _invalid_multipart()
        target.extend(data[start:end])

    def header_field(self, data: bytes, start: int, end: int) -> None:
        self._append_header(self._field, data, start, end)

    def header_value(self, data: bytes, start: int, end: int) -> None:
        self._append_header(self._header_value, data, start, end)

    def header_end(self) -> None:
        key = bytes(self._field).lower()
        if key not in {b"content-type", b"content-disposition"} or key in self._headers:
            raise _invalid_multipart()
        self._headers[key] = bytes(self._header_value)
        self._field.clear()
        self._header_value.clear()

    def headers_finished(self) -> None:
        kind, options = parse_options_header(self._headers.get(b"content-disposition", b""))
        try:
            self._name = options.get(b"name", b"").decode("ascii")
            if kind != b"form-data":
                raise _invalid_multipart()
            if self._name == "audio":
                if self.filename is not None:
                    raise _invalid_multipart()
                self.filename = _safe_filename(options.get(b"filename", b"").decode("utf-8"))
                self.content_type = self._headers.get(b"content-type", b"").decode("ascii").lower()
            elif (
                self._name not in _METADATA_FIELDS
                or self._name in self.metadata
                or b"filename" in options
            ):
                raise _invalid_multipart()
        except UnicodeDecodeError:
            raise _invalid_multipart() from None

    def part_data(self, data: bytes, start: int, end: int) -> None:
        if self._name == "audio":
            self.size += end - start
            if self.size > self.limit:
                raise _too_large()
            self.stream.write(data[start:end])
        else:
            if len(self._value) + end - start > 1024:
                raise _invalid_multipart()
            self._value.extend(data[start:end])

    def part_end(self) -> None:
        if self._name != "audio":
            try:
                value = self._value.decode("utf-8")
            except UnicodeDecodeError:
                raise _invalid_multipart() from None
            if not value or any(ord(character) < 32 for character in value):
                raise _invalid_multipart()
            self.metadata[self._name] = value

    def end(self) -> None:
        self.ended = True


def _safe_filename(filename: str) -> str:
    basename = PurePosixPath(filename.replace("\\", "/")).name
    if (
        not basename
        or len(basename) > 240
        or any(ord(character) < 32 or ord(character) == 127 for character in basename)
    ):
        raise _invalid_multipart()
    return basename


@asynccontextmanager
async def parse_upload(request: Request, *, max_audio_bytes: int) -> AsyncIterator[ParsedUpload]:
    kind, parameters = parse_options_header(request.headers.get("content-type", ""))
    boundary = parameters.get(b"boundary", b"")
    if kind != b"multipart/form-data" or not _BOUNDARY.fullmatch(boundary):
        raise _invalid_multipart()
    total = 0
    limit = max_audio_bytes + _MULTIPART_OVERHEAD
    content_length = request.headers.get("content-length")
    if content_length is not None:
        if (
            not content_length.isascii()
            or not content_length.isdecimal()
            or len(content_length) > 12
        ):
            raise _invalid_multipart()
        if int(content_length) > limit:
            raise _too_large()
    with SpooledTemporaryFile(max_size=256 * 1024, mode="w+b") as spool:
        stream = cast(BinaryIO, spool)
        parts = _MultipartUpload(stream, max_audio_bytes)
        parser = parts.parser(boundary)
        try:
            async for chunk in request.stream():
                total += len(chunk)
                if total > limit:
                    raise _too_large()
                await anyio.to_thread.run_sync(parser.write, chunk)
            parser.finalize()
        except (MultipartParseError, ClientDisconnect):
            raise _invalid_multipart() from None
        if not parts.ended or parts.filename is None or "recorded_at" not in parts.metadata:
            raise _invalid_multipart()
        if parts.size == 0:
            raise _bad_media()
        stream.seek(0)
        yield ParsedUpload(stream, parts.filename, parts.content_type, parts.size, parts.metadata)


@dataclass(frozen=True, slots=True)
class AudioMedia:
    extension: str
    content_type: str
    container: str
    codec: str
    duration_ms: int
    sample_rate: int
    channels: int


PCM_RATE = 16_000
PCM_SAMPLE_BYTES = 4
_FFMPEG_INPUT = (
    "-hide_banner",
    "-v",
    "error",
    "-protocol_whitelist",
    "file",
    "-format_whitelist",
    "wav,mp3,ogg,flac,mov",
    "-max_streams",
    "2",
    "-probesize",
    "2097152",
    "-analyzeduration",
    "2000000",
)
_MEDIA_LIMITS = ("prlimit", "--as=1073741824", "--cpu=30")


def _media_env() -> dict[str, str]:
    # Some host FFmpeg builds initialize OpenBLAS within the address-space cap.
    return os.environ | {"OPENBLAS_NUM_THREADS": "1"}


def decode_pcm(source: BinaryIO, target: BinaryIO, duration_ms: int, timeout: float) -> int:
    """Decode verified source bytes to bounded 16 kHz mono little-endian float PCM."""
    if not 0 < duration_ms <= 900_000:
        raise ValueError("audio duration outside supported range")
    # Compressed formats can include encoder padding or a rounded duration.
    tolerance_ms = 250
    max_samples = (duration_ms + tolerance_ms) * PCM_RATE // 1000
    fd = source.fileno()
    source.seek(0)
    target.seek(0)
    target.truncate()
    try:
        subprocess.run(
            [
                *_MEDIA_LIMITS,
                f"--fsize={max_samples * PCM_SAMPLE_BYTES}",
                "--",
                "ffmpeg",
                *_FFMPEG_INPUT,
                "-nostdin",
                "-xerror",
                "-threads",
                "1",
                "-i",
                f"/proc/self/fd/{fd}",
                "-map",
                "0:a:0",
                "-vn",
                "-sn",
                "-dn",
                "-ac",
                "1",
                "-ar",
                str(PCM_RATE),
                "-c:a",
                "pcm_f32le",
                "-f",
                "f32le",
                "pipe:1",
            ],
            check=True,
            stdout=target,
            stderr=subprocess.DEVNULL,
            timeout=min(30, timeout),
            pass_fds=(fd,),
            env=_media_env(),
        )
    except subprocess.CalledProcessError:
        raise ValueError("could not decode bounded audio") from None
    size = target.seek(0, 2)
    samples = size // PCM_SAMPLE_BYTES
    elapsed_ms = samples * 1000 / PCM_RATE
    if not 0 < samples <= max_samples or size % PCM_SAMPLE_BYTES:
        raise ValueError("invalid decoded audio size")
    if abs(elapsed_ms - duration_ms) > tolerance_ms:
        raise ValueError("decoded audio disagrees with registered duration")
    target.seek(0)
    return samples


def inspect_audio(
    stream: BinaryIO, filename: str, supplied_mime: str, max_seconds: int
) -> AudioMedia:
    extension = PurePosixPath(filename).suffix.lower().removeprefix(".")
    if extension not in _MIME_TYPES or supplied_mime not in (
        _MIME_TYPES[extension] | {"application/octet-stream", ""}
    ):
        raise _bad_media()
    fd = stream.fileno()
    stream.seek(0)
    path = f"/proc/self/fd/{fd}"
    sandbox = (*_MEDIA_LIMITS, "--")
    try:
        probe = subprocess.run(
            [
                *sandbox,
                "ffprobe",
                *_FFMPEG_INPUT,
                "-show_entries",
                "stream=codec_name,codec_type,sample_rate,channels:format=format_name,duration",
                "-of",
                "json",
                path,
            ],
            check=True,
            capture_output=True,
            timeout=8,
            pass_fds=(fd,),
            env=_media_env(),
        )
        if len(probe.stdout) > 65536:
            raise _bad_media()
        metadata = json.loads(probe.stdout)
        if len(metadata["streams"]) != 1:
            raise _bad_media()
        track = metadata["streams"][0]
        container = metadata["format"]["format_name"].split(",")[0]
        codec = track["codec_name"]
        duration = Decimal(metadata["format"]["duration"])
        sample_rate = int(track["sample_rate"])
        channels = int(track["channels"])
        if (
            container != _CONTAINERS[extension]
            or codec not in _CODECS[extension]
            or track["codec_type"] != "audio"
            or not duration.is_finite()
            or not 0 < duration <= max_seconds
            or not 8000 <= sample_rate <= 96000
            or channels not in (1, 2)
        ):
            raise _bad_media()
        subprocess.run(
            [
                *sandbox,
                "ffmpeg",
                *_FFMPEG_INPUT,
                "-nostdin",
                "-xerror",
                "-threads",
                "1",
                "-i",
                path,
                "-map",
                "0:a:0",
                "-f",
                "null",
                "-",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
            pass_fds=(fd,),
            env=_media_env(),
        )
    except (subprocess.SubprocessError, KeyError, TypeError, ValueError, InvalidOperation):
        raise _bad_media() from None
    finally:
        stream.seek(0)
    return AudioMedia(
        extension,
        _RESPONSE_MIME[extension],
        container,
        codec,
        math.ceil(duration * 1000),
        sample_rate,
        channels,
    )
