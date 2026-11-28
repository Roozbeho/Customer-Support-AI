"""Typed Taraneh output shared by the CPU worker and host runner."""

from __future__ import annotations

from itertools import pairwise
from typing import Annotated, Literal, Self
from uuid import uuid5

from pydantic import Field, model_validator

from support_ai.local_ml.assets import TARANEH_REVISION
from support_ai.local_ml.wire import WireModel
from support_ai.providers import AudioInput, Provenance, Segment, Transcript

ASRCharLimit = 128_000
ASRSegmentLimit = 600
Precision = Literal["fp16", "int8", "nf4", "fp32"]
Measure = Annotated[float, Field(ge=0)]


class AsrSegment(WireModel):
    start_ms: Annotated[int, Field(ge=0)]
    end_ms: Annotated[int, Field(gt=0)]
    text: Annotated[str, Field(min_length=1, max_length=10_000)]
    time_source: Literal["whisper_timestamp", "window_bound"] = "whisper_timestamp"

    @model_validator(mode="after")
    def coordinates(self) -> Self:
        if self.start_ms >= self.end_ms or not self.text.strip():
            raise ValueError("invalid ASR segment")
        return self


class AsrOutput(WireModel):
    segments: Annotated[tuple[AsrSegment, ...], Field(max_length=ASRSegmentLimit)]
    disposition: Literal["speech", "no_speech", "incomplete"]
    reason: str | None = None
    device: Literal["cuda", "cpu"]
    precision: Precision
    load_seconds: Measure
    inference_seconds: Measure
    peak_allocated_bytes: Annotated[int, Field(ge=0)] | None
    peak_reserved_bytes: Annotated[int, Field(ge=0)] | None
    fallback: tuple[str, ...] = ()

    @model_validator(mode="after")
    def integrity(self) -> Self:
        if (self.disposition == "speech" and not self.segments) or (
            self.disposition == "no_speech" and self.segments
        ):
            raise ValueError("wrong segment count for ASR disposition")
        if (self.disposition == "incomplete") != (self.reason is not None):
            raise ValueError("wrong ASR failure reason")
        if sum(len(segment.text) + 1 for segment in self.segments) > ASRCharLimit:
            raise ValueError("ASR transcript exceeds its size bound")
        if (self.device == "cpu") != (self.precision == "fp32"):
            raise ValueError("ASR precision is invalid for device")
        if (self.device == "cuda") != (
            self.peak_allocated_bytes is not None and self.peak_reserved_bytes is not None
        ):
            raise ValueError("ASR allocator metrics do not match device")
        return self


class RealTranscript(Transcript):
    full_text: Annotated[str, Field(max_length=ASRCharLimit)]
    segments: tuple[Segment, ...] = Field(max_length=ASRSegmentLimit)
    disposition: Literal["speech", "no_speech"]
    timestamp_granularity_ms: Literal[20] | None = 20

    @model_validator(mode="after")
    def real_shape(self) -> Self:
        if self.provenance.synthetic or self.provenance.contract_version != "2":
            raise ValueError("expected real ASR provenance")
        if bool(self.segments) != (self.disposition == "speech"):
            raise ValueError("wrong segment count for real transcript")
        if any(
            segment.role != "unknown" or segment.confidence is not None for segment in self.segments
        ):
            raise ValueError("real transcript speaker and confidence are unavailable")
        if any(left.end_ms > right.start_ms for left, right in pairwise(self.segments)):
            raise ValueError("real transcript segments overlap")
        return self


def to_transcript(source: AudioInput, output: AsrOutput) -> RealTranscript:
    if output.disposition == "incomplete":
        raise ValueError("incomplete ASR is a separate artifact")
    transcript_id = uuid5(source.run_id, "taraneh-transcript-v2")
    segments = tuple(
        Segment(
            id=uuid5(transcript_id, str(index)),
            start_ms=segment.start_ms,
            end_ms=segment.end_ms,
            text=segment.text,
            role="unknown",
        )
        for index, segment in enumerate(output.segments)
    )
    return RealTranscript(
        id=transcript_id,
        call_id=source.call_id,
        run_id=source.run_id,
        audio_id=source.audio_id,
        duration_ms=source.duration_ms,
        full_text=" ".join(segment.text for segment in segments),
        segments=segments,
        disposition=output.disposition,
        timestamp_granularity_ms=(
            None
            if any(segment.time_source == "window_bound" for segment in output.segments)
            else 20
        ),
        provenance=Provenance(
            provider="local_taraneh",
            model="areffarhadi/Taraneh-WLarge",
            model_version="taraneh-v2",
            model_revision=TARANEH_REVISION,
            contract_version="2",
            synthetic=False,
        ),
    )
