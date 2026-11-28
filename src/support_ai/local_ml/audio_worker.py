"""Stream an authenticated recording through the host-only ASR transport."""

from __future__ import annotations

import hashlib
import json
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from pydantic import ValidationError

from support_ai.local_ml.asr_contract import AsrOutput
from support_ai.local_ml.wire import BLOCK_BYTES, Audio, Request, call
from support_ai.persistence.storage import ObjectReference, ObjectStorage, StorageError
from support_ai.providers import ProviderError


def transcribe(
    storage: ObjectStorage,
    reference: ObjectReference,
    socket_path: Path,
    request: Request,
    cancelled: Callable[[], bool],
) -> AsrOutput:
    expected = request.body
    if not isinstance(expected, Audio):
        raise ValueError("expected an audio request")
    try:
        with tempfile.TemporaryFile() as verified, storage.open(reference) as source:
            digest = hashlib.sha256()
            size = 0
            while True:
                if cancelled():
                    raise ProviderError("ml_cancelled", retryable=True)
                if time.monotonic() >= request.deadline:
                    raise ProviderError("ml_timeout", retryable=True)
                chunk = source.read(min(BLOCK_BYTES, expected.size - size + 1))
                if not chunk:
                    break
                size += len(chunk)
                if size > expected.size:
                    raise ProviderError("source_audio_mismatch", retryable=False)
                verified.write(chunk)
                digest.update(chunk)
            if size != expected.size or digest.hexdigest() != expected.sha256:
                raise ProviderError("source_audio_mismatch", retryable=False)
            verified.seek(0)
            result = call(socket_path, request, audio=verified, cancelled=cancelled)
    except StorageError as exc:
        raise ProviderError(
            "source_audio_unavailable", retryable=exc.code == "unavailable"
        ) from None
    try:
        return AsrOutput.model_validate_json(json.dumps(result))
    except ValidationError:
        raise ProviderError("invalid_asr_output", retryable=False) from None
