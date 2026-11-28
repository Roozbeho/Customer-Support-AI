import pytest

pytestmark = [pytest.mark.m06, pytest.mark.integration]


def test_pinned_media_image_validates_supported_encodings(infra):
    _, _, compose = infra
    probe = r"""import shutil
import subprocess
import tempfile

from support_ai.media import inspect_audio
from support_ai.errors import ApiError

assert shutil.which("prlimit")
for ext, codec, mime in [
    ("wav", "pcm_s16le", "audio/wav"), ("mp3", "libmp3lame", "audio/mpeg"),
    ("ogg", "libopus", "audio/ogg"), ("ogg", "libvorbis", "audio/ogg"),
    ("flac", "flac", "audio/flac"), ("m4a", "aac", "audio/mp4"),
]:
    with tempfile.TemporaryDirectory() as folder:
        path = folder + "/test." + ext
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
            "-i", "sine=frequency=440:duration=0.3", "-ac", "1", "-ar", "48000",
            "-c:a", codec, path], check=True, timeout=5)
        with open(path, "rb") as file:
            measured = inspect_audio(file, "synthetic." + ext, mime, 1)
            assert measured.extension == ext
            assert measured.sample_rate == 48000 and measured.channels == 1
            assert 200 <= measured.duration_ms <= 400
            try:
                inspect_audio(file, "misleading." + ext, "application/pdf", 1)
            except ApiError as error:
                assert error.status == 415
            else:
                raise AssertionError("MIME spoof passed")
with tempfile.TemporaryFile() as truncated:
    truncated.write(b"RIFF\x00\x00\x00\x00WAVEfmt ")
    truncated.seek(0)
    try:
        inspect_audio(truncated, "broken.wav", "audio/wav", 1)
    except ApiError as error:
        assert error.status == 415
    else:
        raise AssertionError("Accepted truncated WAV")
print("All six pinned media format checks and negative validation passed.")
"""
    result = compose("exec", "-T", "api", "python", "-", source=probe)
    assert "six pinned media format checks" in result


def test_real_storage_recovery_and_protected_playback(infra):
    import os

    import httpx
    from test_identity import _browser_token

    project, endpoint, compose = infra
    probe = r"""import hashlib
import io
import os
import wave
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event
from uuid import uuid4

from psycopg.errors import DivisionByZero
from sqlalchemy import event, insert, select, update
from support_ai.catalog import MANUAL_SOURCE
from support_ai.persistence.database import sync_engine
from support_ai.persistence.schema_v1 import (
    audio_files, audio_object_history, calls, upload_attempts, user_roles,
)
from support_ai.persistence.storage import (
    ObjectMetadata, ObjectReference, S3Storage, StorageError, verify_object,
)
from support_ai.settings import Settings
from support_ai.storage_ops import (
    Attempt, probe_original, reconcile_attempts, restore_original, untracked_inventory,
)

settings = Settings()
assert settings.test_project == os.environ["MEDIA_PROJECT"]
engine = sync_engine(settings)
storage = S3Storage(settings.s3_endpoint_url, settings.s3_region,
                    "maintenance", os.environ["MEDIA_SYNTHETIC_SECRET"])
audio = io.BytesIO()
with wave.open(audio, "wb") as wav:
    wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
    wav.writeframes(b"\0" * 1600)
data = audio.getvalue()
expected = ObjectMetadata(len(data), "audio/wav", hashlib.sha256(data).hexdigest())
now = datetime.now(UTC)

with engine.begin() as db:
    actor = db.scalar(select(user_roles.c.user_id).where(user_roles.c.role_code == "super_admin")
                      .limit(1))
    call = db.scalar(insert(calls).values(source_id=MANUAL_SOURCE, owner_id=actor,
                     recorded_at=now, registered_at=now).returning(calls.c.id))
    current = Attempt.create(call, settings.storage_bucket, "wav", now)
    abandoned = Attempt.create(call, settings.storage_bucket, "wav", now)
    db.execute(current.reservation(now))
    db.execute(abandoned.reservation(now - timedelta(hours=2)))
storage.write(current.reference, audio, expected)
verify_object(storage, current.reference, expected)
with engine.begin() as db:
    db.execute(update(upload_attempts).where(upload_attempts.c.id == current.id)
               .values(state="FINALIZED"))
    media = db.scalar(insert(audio_files).values(
        call_id=call, attempt_id=current.id, original_name="synthetic.wav", mime_type="audio/wav",
        container="wav", codec="pcm_s16le", byte_count=len(data), duration_ms=100, sample_rate=8000,
        channels=1, sha256=expected.sha256,
    ).returning(audio_files.c.id))
assert reconcile_attempts(engine, storage) >= 1
storage.write(abandoned.reference, audio, expected)
with engine.begin() as db:
    db.execute(update(upload_attempts).where(upload_attempts.c.id == abandoned.id)
               .values(cleanup_after=now))
assert reconcile_attempts(engine, storage) >= 1
try:
    storage.head(abandoned.reference)
except StorageError as error:
    assert error.code == "missing"
else:
    raise AssertionError("Late write survived tombstone reconciliation.")
verify_object(storage, current.reference, expected)

invalid_credentials = S3Storage(settings.s3_endpoint_url, settings.s3_region,
                                "reader", "invalid-synthetic-credential")
try:
    probe_original(engine, invalid_credentials, media)
except StorageError as error:
    assert error.code == "denied"
else:
    raise AssertionError("Denied credentials were treated as a readable object.")
with engine.connect() as db:
    assert db.scalar(select(audio_files.c.availability)
                     .where(audio_files.c.id == media)) == "AVAILABLE"

unknown = ObjectReference(settings.storage_bucket, f"calls/untracked-{uuid4().hex}")
storage.write(unknown, audio, expected)
cursor = None
seen = []
for _ in range(20):
    page, cursor = untracked_inventory(engine, storage, settings.storage_bucket, cursor, limit=3)
    seen.extend(page)
    if cursor is None:
        break
assert unknown in seen
verify_object(storage, unknown, expected)
storage.delete(unknown)

storage.delete(current.reference)
assert probe_original(engine, storage, media) == "MISSING"

def fail_database(conn, cursor, statement, parameters, context, executemany):
    if statement.startswith("INSERT INTO audio_object_history"):
        cursor.execute("SELECT 1/0")

event.listen(engine, "before_cursor_execute", fail_database)
try:
    restore_original(engine, storage, media, actor, audio,
                    expected_generation=1, reason="isolated database failure")
except DivisionByZero as error:
    assert error.sqlstate == "22012"
else:
    raise AssertionError("Restoration committed despite PostgreSQL failure.")
finally:
    event.remove(engine, "before_cursor_execute", fail_database)
with engine.begin() as db:
    assert db.execute(select(audio_files.c.generation, audio_files.c.availability)
                      .where(audio_files.c.id == media)).one() == (1, "MISSING")
    failed = db.execute(select(upload_attempts).where(
        upload_attempts.c.call_id == call, upload_attempts.c.state == "RESERVED",
    )).mappings().one()
    verify_object(storage, ObjectReference(failed["bucket"], failed["object_key"]), expected)
    db.execute(update(upload_attempts).where(upload_attempts.c.id == failed["id"]).values(
        lease_expires_at=now, cleanup_after=now,
    ))
assert reconcile_attempts(engine, storage) >= 1
started, resume = Event(), Event()

class DelayedMissing:
    def head(self, reference):
        started.set()
        assert resume.wait(timeout=10)
        return storage.head(reference)

with ThreadPoolExecutor(max_workers=1) as pool:
    delayed = pool.submit(probe_original, engine, DelayedMissing(), media)
    try:
        assert started.wait(timeout=5)
        replacement = restore_original(engine, storage, media, actor, audio,
                                       expected_generation=1, reason="isolated test recovery")
    finally:
        resume.set()
    assert delayed.result(timeout=5) == "STALE"
assert replacement != current.reference
verify_object(storage, replacement, expected)
with engine.connect() as db:
    assert db.execute(select(audio_files.c.generation, audio_files.c.availability)
                      .where(audio_files.c.id == media)).one() == (2, "AVAILABLE")
    assert db.scalar(select(audio_object_history.c.attempt_id)
                     .where(audio_object_history.c.audio_id == media)) == current.id
print(call)
engine.dispose()
"""
    call = compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-e",
        "MEDIA_PROJECT",
        "-e",
        "MEDIA_SYNTHETIC_SECRET",
        "api",
        "python",
        "-",
        source=probe,
        variables={
            "MEDIA_PROJECT": project,
            "MEDIA_SYNTHETIC_SECRET": os.environ["SUPPORT_STORAGE_MAINT"],
        },
    ).strip()
    url = f"/api/v1/calls/{call}/audio"
    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        assert client.get(url).status_code == 401
        token = _browser_token(client, project, endpoint, "synthetic-admin")
        auth = {"Authorization": f"Bearer {token}"}
        full = client.get(url, headers=auth)
        assert full.status_code == 200 and len(full.content) == 1644
        assert (
            full.content.startswith(b"RIFF")
            and full.headers["cache-control"] == "private, no-store"
        )
        assert full.headers["x-content-type-options"] == "nosniff"
        ranged = client.get(url, headers={**auth, "Range": "bytes=3-19"})
        assert ranged.status_code == 206 and ranged.content == full.content[3:20]
        assert ranged.headers["content-range"] == "bytes 3-19/1644"
        assert client.get(url, headers={**auth, "Range": "bytes=1-4,6-9"}).status_code == 416


def test_concurrent_parser_spool_measurements(infra):
    _, _, compose = infra
    probe = r"""import asyncio
import os
import resource

from starlette.requests import Request
from support_ai.media import parse_upload

prefix = (
    b'--probe\r\nContent-Disposition: form-data; name="recorded_at"\r\n\r\n'
    b'2026-11-27T12:00:00Z\r\n--probe\r\n'
    b'Content-Disposition: form-data; name="audio"; filename="sample.wav"\r\n'
    b'Content-Type: audio/wav\r\n\r\n'
)
sample = b"x" * 65536
tail = b"\r\n--probe--\r\n"
measurements = []
all_open = asyncio.Event()

async def spool():
    body = iter([prefix, *([sample] * 32), tail])

    async def receive():
        chunk = next(body, None)
        return {"type": "http.request", "body": chunk or b"", "more_body": chunk is not None}

    request = Request(
        {"type": "http", "headers": [(b"content-type", b"multipart/form-data; boundary=probe")]},
        receive,
    )
    async with parse_upload(request, max_audio_bytes=2 * 1024 * 1024) as upload:
        measurements.append(os.fstat(upload.stream.fileno()).st_size)
        if len(measurements) == 2:
            all_open.set()
        await asyncio.wait_for(all_open.wait(), timeout=5)

async def main():
    baseline = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    await asyncio.gather(spool(), spool())
    assert measurements == [2097152, 2097152]
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(f"concurrent_spool_bytes={sum(measurements)} "
          f"baseline_rss_kib={baseline} peak_rss_kib={peak}")

asyncio.run(main())
"""
    result = compose("exec", "-T", "api", "python", "-", source=probe)
    print(result.strip())
    assert "concurrent_spool_bytes=4194304" in result
