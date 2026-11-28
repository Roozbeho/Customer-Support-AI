"""Bounded, timestamped inference over the pinned Taraneh Whisper checkpoint."""

from __future__ import annotations

import subprocess
import tempfile
import time
from collections.abc import Callable, Iterator, Sequence
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic import JsonValue

from support_ai.local_ml.asr_contract import (
    ASRCharLimit,
    AsrOutput,
    AsrSegment,
    ASRSegmentLimit,
    Precision,
)
from support_ai.local_ml.wire import Audio, Request
from support_ai.media import PCM_RATE, decode_pcm
from support_ai.providers import ProviderError, normalize_persian

if TYPE_CHECKING:
    from support_ai.local_ml.child import Handler, Mode

WINDOW_MS = 30_000
OVERLAP_MS = 1500
GRANULARITY_MS = 20
NORMAL_TOKENS = 360
REDUCED_TOKENS = 192


def windows(samples: int, window_ms: int = WINDOW_MS) -> Iterator[tuple[int, int]]:
    width = window_ms * PCM_RATE // 1000
    stride = width - OVERLAP_MS * PCM_RATE // 1000
    start = 0
    while start < samples:
        end = min(start + width, samples)
        yield start, end
        if end == samples:
            return
        start += stride


def decode_timestamps(
    tokens: Sequence[int],
    *,
    eos: int,
    timestamp_begin: int,
    limit_ms: int,
    base_ms: int,
    decode: Callable[[list[int]], str],
) -> tuple[list[AsrSegment], str | None]:
    segments: list[AsrSegment] = []
    start = 0
    last_timestamp = -1
    found_eos = False
    contents: list[int] = []
    for token in tokens:
        if token == eos:
            found_eos = True
            break
        if token < timestamp_begin:
            if last_timestamp < 0 or token >= eos:
                return segments, "asr_bad_timestamp_tokens"
            contents.append(token)
            continue
        end = (token - timestamp_begin) * GRANULARITY_MS
        if end < last_timestamp or end > limit_ms + 2 * GRANULARITY_MS:
            return segments, "asr_timestamp_outside_audio"
        end = min(end, limit_ms)
        if contents:
            text = decode(contents)
            if text.strip():
                if end <= start or len(text) > 10_000:
                    return segments, "asr_invalid_segment"
                segments.append(
                    AsrSegment(start_ms=base_ms + start, end_ms=base_ms + end, text=text)
                )
            contents.clear()
        start = end
        last_timestamp = end
    if not found_eos:
        return segments, "asr_decoder_exhausted"
    if contents:
        # The pinned Whisper decoder can emit an initial zero timestamp and EOS
        # with complete text but no closing timestamp. Mirror its single-window
        # time bounds and report the reduced precision explicitly.
        if not segments and last_timestamp == 0 and limit_ms > 0:
            text = decode(contents)
            if text.strip() and len(text) <= 10_000:
                return [
                    AsrSegment(
                        start_ms=base_ms,
                        end_ms=base_ms + limit_ms,
                        text=text,
                        time_source="window_bound",
                    )
                ], None
        return segments, "asr_missing_end_timestamp"
    return segments, None


def merge_window(segments: list[AsrSegment], new: Sequence[AsrSegment]) -> bool:
    """Remove repeated overlapping segments and detect unresolved boundary conflicts."""
    conflict = False
    for segment in new:
        overlapping = [
            previous
            for previous in reversed(segments)
            if previous.end_ms > segment.start_ms and previous.start_ms < segment.end_ms
        ]
        if len(overlapping) == 1:
            previous = overlapping[0]
            if previous.time_source == segment.time_source == "window_bound":
                left, right = previous.text.split(), segment.text.split()
                repeated = next(
                    (
                        count
                        for count in range(min(len(left), len(right), 64), 0, -1)
                        if left[-count:] == right[:count]
                    ),
                    0,
                )
                # Whole-window bounds cannot locate a word at the seam. Keep
                # the union of the original intervals and only drop exact repeats.
                suffix = segment.text.split(maxsplit=repeated)[repeated:] if repeated else []
                remainder = suffix[0] if suffix else (segment.text if not repeated else "")
                combined = " ".join(part for part in (previous.text, remainder) if part)
                if len(combined) <= 10_000:
                    segments[segments.index(previous)] = AsrSegment(
                        start_ms=min(previous.start_ms, segment.start_ms),
                        end_ms=max(previous.end_ms, segment.end_ms),
                        text=combined,
                        time_source="window_bound",
                    )
                    continue
        equivalent = any(
            normalize_persian(previous.text) == normalize_persian(segment.text)
            and (min(previous.end_ms, segment.end_ms) - max(previous.start_ms, segment.start_ms))
            * 2
            >= min(previous.end_ms - previous.start_ms, segment.end_ms - segment.start_ms)
            for previous in overlapping
        )
        if equivalent:
            continue
        if overlapping:
            conflict = True
        segments.append(segment)
    segments.sort(key=lambda item: item.start_ms)
    return conflict


class Taraneh:
    def __init__(self, path: Path, mode: Mode) -> None:
        self.torch = import_module("torch")
        self.numpy = import_module("numpy")
        transformers = import_module("transformers")
        self.device: Literal["cpu", "cuda"] = "cpu" if mode == "taraneh_cpu" else "cuda"
        self.precision: Precision
        self.max_tokens = REDUCED_TOKENS if mode == "taraneh_cuda_small" else NORMAL_TOKENS
        self.window_ms = 20_000 if mode == "taraneh_cuda_small" else WINDOW_MS
        self.dtype = self.torch.float32 if self.device == "cpu" else self.torch.float16
        options: dict[str, Any] = {"device_map": {"": self.device}}
        self.precision = "fp32" if self.device == "cpu" else "fp16"
        if mode == "taraneh_int8":
            self.precision = "int8"
            options["quantization_config"] = transformers.BitsAndBytesConfig(load_in_8bit=True)
        if mode == "taraneh_nf4":
            self.precision = "nf4"
            options["quantization_config"] = transformers.BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=self.dtype,
            )
        if self.device == "cuda" and not self.torch.cuda.is_available():
            raise ProviderError("asr_cuda_unavailable", retryable=True)
        if self.device == "cpu":
            self.torch.set_num_threads(2)
        else:
            self.torch.cuda.reset_peak_memory_stats()
        started = time.monotonic()
        try:
            self.processor = transformers.WhisperProcessor.from_pretrained(
                str(path), local_files_only=True
            )
            self.model = transformers.WhisperForConditionalGeneration.from_pretrained(
                str(path),
                local_files_only=True,
                use_safetensors=True,
                dtype=self.dtype,
                attn_implementation="sdpa",
                **options,
            ).eval()
        except self.torch.OutOfMemoryError:
            raise ProviderError(
                "asr_cuda_load_oom" if self.device == "cuda" else "asr_cpu_oom", retryable=True
            ) from None
        except (ValueError, ImportError, RuntimeError, NotImplementedError):
            if self.precision in {"int8", "nf4"}:
                raise ProviderError("asr_quantization_unavailable", retryable=False) from None
            raise
        if self.device == "cuda":
            self.torch.cuda.synchronize()
        self.load_seconds = time.monotonic() - started
        if any(parameter.device.type != self.device for parameter in self.model.parameters()):
            raise ProviderError("asr_bad_device_placement", retryable=False)
        if self.precision in {"int8", "nf4"}:
            bitsandbytes = import_module("bitsandbytes")
            quantized_type = (
                bitsandbytes.nn.Linear8bitLt
                if self.precision == "int8"
                else bitsandbytes.nn.Linear4bit
            )
            if not any(isinstance(module, quantized_type) for module in self.model.modules()):
                raise ProviderError("asr_quantization_unavailable", retryable=False)
        config = self.model.generation_config
        config.forced_decoder_ids = None
        self.prefix = [
            config.decoder_start_token_id,
            config.lang_to_id["<|fa|>"],
            config.task_to_id["transcribe"],
        ]
        self.eos = config.eos_token_id
        self.timestamp_begin = config.no_timestamps_token_id + 1

    def _generate(self, waveform: Any) -> list[int]:
        encoded = self.processor.feature_extractor(
            waveform, sampling_rate=PCM_RATE, return_tensors="pt", return_attention_mask=True
        )
        with self.torch.inference_mode():
            result = self.model.generate(
                encoded.input_features.to(self.device, self.dtype),
                attention_mask=encoded.attention_mask.to(self.device),
                language="fa",
                task="transcribe",
                return_timestamps=True,
                force_unique_generate_call=True,
                return_dict_in_generate=True,
                condition_on_prev_tokens=False,
                max_new_tokens=self.max_tokens,
                num_beams=1,
            )
        tokens: list[int] = result.sequences[0].tolist()
        return tokens

    def __call__(self, request: Request, spool: Path | None) -> AsrOutput:
        audio = request.body
        if not isinstance(audio, Audio) or spool is None:
            raise ProviderError("ml_protocol_error", retryable=False)
        started = time.monotonic()
        try:
            with spool.open("rb") as source, tempfile.TemporaryFile(dir=spool.parent) as pcm:
                count = decode_pcm(source, pcm, audio.duration_ms, request.deadline - started)
                waveform = self.numpy.memmap(pcm, mode="r", dtype="<f4", shape=(count,))
                try:
                    segments, reason = self._segments(waveform, audio.duration_ms)
                finally:
                    del waveform
        except self.torch.OutOfMemoryError:
            raise ProviderError(
                "asr_cuda_decode_oom" if self.device == "cuda" else "asr_cpu_oom", retryable=True
            ) from None
        except subprocess.TimeoutExpired:
            raise ProviderError("asr_preprocess_timeout", retryable=True) from None
        except (OSError, ValueError):
            raise ProviderError("asr_invalid_audio", retryable=False) from None
        cuda = self.torch.cuda if self.device == "cuda" else None
        if cuda is not None:
            cuda.synchronize()
        return AsrOutput(
            segments=tuple(segments),
            disposition="incomplete" if reason else ("speech" if segments else "no_speech"),
            reason=reason,
            device=self.device,
            precision=self.precision,
            load_seconds=self.load_seconds,
            inference_seconds=time.monotonic() - started,
            peak_allocated_bytes=int(cuda.max_memory_allocated()) if cuda is not None else None,
            peak_reserved_bytes=int(cuda.max_memory_reserved()) if cuda is not None else None,
        )

    def _segments(self, waveform: Any, duration_ms: int) -> tuple[list[AsrSegment], str | None]:
        segments: list[AsrSegment] = []
        for first, last in windows(len(waveform), self.window_ms):
            window = waveform[first:last]
            if not self.numpy.isfinite(window).all():
                return segments, "asr_nonfinite_pcm"
            if float(self.numpy.abs(window).max()) <= 0.00001:
                continue
            base_ms = first * 1000 // PCM_RATE
            limit_ms = min(duration_ms - base_ms, (last - first) * 1000 // PCM_RATE)
            tokens = self._generate(window)
            if tokens[: len(self.prefix)] != self.prefix:
                return segments, "asr_unexpected_decoder_prefix"
            new, reason = decode_timestamps(
                tokens[len(self.prefix) :],
                eos=self.eos,
                timestamp_begin=self.timestamp_begin,
                limit_ms=limit_ms,
                base_ms=base_ms,
                decode=lambda ids: str(
                    self.processor.tokenizer.decode(ids, skip_special_tokens=True)
                ),
            )
            conflict = merge_window(segments, new)
            if (
                len(segments) > ASRSegmentLimit
                or sum(len(item.text) + 1 for item in segments) > ASRCharLimit
            ):
                return self._bounded_partial(segments), "asr_transcript_bound"
            if reason or conflict:
                return segments, reason or "asr_overlap_conflict"
        return segments, None

    @staticmethod
    def _bounded_partial(segments: list[AsrSegment]) -> list[AsrSegment]:
        total = 0
        for index, segment in enumerate(segments):
            total += len(segment.text) + 1
            if total > ASRCharLimit or index == ASRSegmentLimit:
                return segments[:index]
        return segments


def load_handler(mode: Mode, model_path: Path) -> Handler:
    model = Taraneh(model_path, mode)

    def infer(request: Request, spool: Path | None) -> dict[str, JsonValue]:
        result: dict[str, JsonValue] = model(request, spool).model_dump(mode="json")
        return result

    return infer
