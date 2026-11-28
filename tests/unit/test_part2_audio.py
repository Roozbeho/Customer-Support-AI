import hashlib
import io
import struct
import subprocess
import time
import wave
from uuid import uuid4

import pytest
from pydantic import ValidationError

from support_ai.local_ml import audio_worker
from support_ai.local_ml.asr import decode_timestamps, merge_window, windows
from support_ai.local_ml.asr_contract import AsrOutput, AsrSegment, to_transcript
from support_ai.local_ml.wire import Audio, Request
from support_ai.media import PCM_RATE, decode_pcm, inspect_audio
from support_ai.persistence.storage import ObjectReference
from support_ai.providers import AudioInput, ProviderError, Transcript, normalize_persian

pytestmark = pytest.mark.unit


def wave_stereo(path):
    with wave.open(str(path), "wb") as stream:
        stream.setparams((2, 2, 8000, 0, "NONE", "not compressed"))
        stream.writeframes(struct.pack("<hh", 1600, 800) * 8000)
    return path


def test_resamples_original_stereo_pcm_with_bounded_output(tmp_path):
    path = wave_stereo(tmp_path / "stereo.wav")
    with path.open("rb") as source, (tmp_path / "decoded").open("w+b") as target:
        media = inspect_audio(source, "stereo.wav", "audio/wav", 10)
        assert (media.sample_rate, media.channels, media.duration_ms) == (8000, 2, 1000)
        assert decode_pcm(source, target, media.duration_ms, 10) == PCM_RATE
        assert len(target.read()) == PCM_RATE * 4
        with pytest.raises(ValueError, match="bounded audio"):
            decode_pcm(source, target, 300, 10)
        with pytest.raises(ValueError, match="registered duration"):
            decode_pcm(source, target, 1800, 10)


def test_corrupt_and_timed_out_audio_fail_explicitly(tmp_path, monkeypatch):
    audio = tmp_path / "bad"
    audio.write_bytes(b"invalid")
    with audio.open("rb") as source, (tmp_path / "decoded").open("w+b") as target:
        with pytest.raises(ValueError, match="could not decode"):
            decode_pcm(source, target, 1000, 10)

        def timeout(*args, **kwargs):
            raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

        monkeypatch.setattr(subprocess, "run", timeout)
        with pytest.raises(subprocess.TimeoutExpired):
            decode_pcm(source, target, 1000, 0.1)


def test_windows_cover_full_recording_and_token_decoder_preserves_source_spans():
    assert list(windows(61 * PCM_RATE)) == [(0, 480000), (456000, 936000), (912000, 976000)]
    literal = " پرداخت نكردم ۱۲۳."
    segments, reason = decode_timestamps(
        [101, 1, 151, 100],
        eos=100,
        timestamp_begin=101,
        limit_ms=30000,
        base_ms=28500,
        decode=lambda ids: literal,
    )
    assert reason is None
    assert segments == [AsrSegment(start_ms=28500, end_ms=29500, text=literal)]
    assert "نکردم" in normalize_persian(literal) and "۱۲۳" in normalize_persian(literal)
    duplicate = AsrSegment(start_ms=28600, end_ms=29400, text=literal)
    assert not merge_window(segments, [duplicate])
    assert len(segments) == 1
    assert merge_window(segments, [duplicate.model_copy(update={"text": "مشکل دیگری دارم"})])


@pytest.mark.parametrize(
    ("tokens", "expected"),
    [
        ([101, 1, 104], "asr_decoder_exhausted"),
        ([102, 1, 100], "asr_missing_end_timestamp"),
        ([101, 1, 1600, 100], "asr_timestamp_outside_audio"),
        ([100], None),
    ],
)
def test_timestamp_failure_never_masquerades_as_complete(tokens, expected):
    _, reason = decode_timestamps(
        tokens,
        eos=100,
        timestamp_begin=101,
        limit_ms=5000,
        base_ms=0,
        decode=lambda _: "متن",
    )
    assert reason == expected


def test_whisper_single_window_bound_is_explicit():
    segments, reason = decode_timestamps(
        [101, 1, 100],
        eos=100,
        timestamp_begin=101,
        limit_ms=5000,
        base_ms=0,
        decode=lambda _: "متن کامل",
    )
    assert reason is None
    assert segments == [
        AsrSegment(start_ms=0, end_ms=5000, text="متن کامل", time_source="window_bound")
    ]


def output(segments=(), disposition="no_speech", reason=None):
    return AsrOutput(
        segments=segments,
        disposition=disposition,
        reason=reason,
        device="cuda",
        precision="fp16",
        load_seconds=0.1,
        inference_seconds=0.2,
        peak_allocated_bytes=1,
        peak_reserved_bytes=1,
    )


def test_real_transcript_is_versioned_and_preserves_literal_text_and_no_speech():
    source = AudioInput(
        call_id=uuid4(),
        run_id=uuid4(),
        audio_id=uuid4(),
        reference=ObjectReference("example", "private"),
        duration_ms=1000,
        scenario="example",
    )
    literal = " سفارش من نرسیده."
    item = AsrSegment(start_ms=0, end_ms=1000, text=literal)
    speech = output((item,), "speech")
    transcript = to_transcript(source, speech)
    assert transcript.full_text == literal
    assert transcript.segments[0].role == "unknown"
    assert transcript.segments[0].confidence is None
    assert to_transcript(source, speech) == transcript
    empty = to_transcript(source, output())
    assert empty.full_text == "" and empty.segments == ()
    assert empty.disposition == "no_speech"
    with pytest.raises(ValidationError):
        Transcript.model_validate(empty.model_dump())
    with pytest.raises(ValueError, match="separate artifact"):
        to_transcript(source, output((item,), "incomplete", "asr_decoder_exhausted"))


def test_storage_bytes_verified_before_model_rpc(tmp_path, monkeypatch):
    class Storage:
        def __init__(self, body):
            self.body = body

        def open(self, ref):
            return io.BytesIO(self.body)

    expected = b"original audio"
    request = Request(
        body=Audio(
            size=len(expected), sha256=hashlib.sha256(expected).hexdigest(), duration_ms=1000
        ),
        deadline=time.monotonic() + 5,
    )
    seen = []

    def model(_, request, audio, cancelled):
        seen.append(audio.read())
        return output().model_dump(mode="json")

    monkeypatch.setattr(audio_worker, "call", model)
    ref = ObjectReference("example", "private")
    assert (
        audio_worker.transcribe(Storage(expected), ref, tmp_path, request, lambda: False)
        == output()
    )
    for corrupt in (b"x" * len(expected), expected[:-1], expected + b"x"):
        with pytest.raises(ProviderError, match="source_audio_mismatch"):
            audio_worker.transcribe(Storage(corrupt), ref, tmp_path, request, lambda: False)
    with pytest.raises(ProviderError, match="ml_cancelled"):
        audio_worker.transcribe(Storage(expected), ref, tmp_path, request, lambda: True)
    assert seen == [expected]


def test_adjacent_coarse_windows_keep_the_union_and_exact_repeated_seam():
    first = AsrSegment(
        start_ms=0,
        end_ms=30_000,
        text="سفارش من هنوز",
        time_source="window_bound",
    )
    next_window = AsrSegment(
        start_ms=28_500,
        end_ms=58_500,
        text="من هنوز نرسیده",
        time_source="window_bound",
    )
    merged = [first]
    assert not merge_window(merged, [next_window])
    [segment] = merged
    assert (segment.start_ms, segment.end_ms, segment.time_source) == (0, 58_500, "window_bound")
    assert segment.text == "سفارش من هنوز نرسیده"


@pytest.mark.parametrize(
    ("speech", "valid"),
    [
        ("مرسولهٔ من هنوز تحویل نشده است.", True),
        ("سفارشم به دستم نرسید.", True),
        ("مرسوله من امروز تحویل داده شد.", False),
        ("سلام امروز وقت ندارم.", False),
    ],
)
def test_delivery_fixture_uses_essential_meaning(speech, valid):
    from pathlib import Path
    from runpy import run_path

    verify = run_path(str(Path(__file__).parents[2] / "scripts/part2_gpu_smoke.py"))[
        "verify_shipping"
    ]
    output = AsrOutput(
        segments=(AsrSegment(start_ms=0, end_ms=995, text=speech, time_source="window_bound"),),
        disposition="speech",
        device="cuda",
        precision="fp16",
        load_seconds=1.0,
        inference_seconds=1.0,
        peak_allocated_bytes=1,
        peak_reserved_bytes=2,
    )
    if valid:
        verify(output, 1000)
    else:
        with pytest.raises(AssertionError):
            verify(output, 1000)


@pytest.mark.parametrize("scenario", ["ok", "decoder_prefix", "bad_pcm", "timeout"])
def test_asr_stage_distinguishes_valid_and_partial_outputs(tmp_path, monkeypatch, scenario):
    from types import SimpleNamespace as NS

    import support_ai.local_ml.asr as adapter
    from support_ai.providers import ProviderError

    class OutOfMemoryError(Exception):
        pass

    def pcm(*args):
        if scenario == "timeout":
            raise subprocess.TimeoutExpired("ffmpeg", 1)
        return 16000

    monkeypatch.setattr(adapter, "decode_pcm", pcm)
    runtime = adapter.Taraneh.__new__(adapter.Taraneh)
    runtime.device, runtime.precision = "cpu", "fp32"
    runtime.window_ms = 30_000
    runtime.load_seconds = 1.0
    runtime.prefix, runtime.eos, runtime.timestamp_begin = [500], 50, 100
    runtime.processor = NS(tokenizer=NS(decode=lambda *args, **kwargs: "سفارش نرسیده"))
    runtime.torch = NS(OutOfMemoryError=OutOfMemoryError)
    runtime.numpy = NS(
        memmap=lambda *args, **kwargs: [0.5] * 16000,
        isfinite=lambda _: NS(all=lambda: scenario != "bad_pcm"),
        abs=lambda _: NS(max=lambda: 0.5),
    )
    runtime._generate = lambda _: [999] if scenario == "decoder_prefix" else [500, 100, 3, 150, 50]
    path = tmp_path / "audio"
    path.write_bytes(b"synthetic")
    request = Request(
        deadline=time.monotonic() + 2,
        body=Audio(size=9, sha256="0" * 64, duration_ms=1000),
    )
    if scenario == "timeout":
        with pytest.raises(ProviderError, match="asr_preprocess_timeout"):
            runtime(request, path)
    else:
        output = runtime(request, path)
        if scenario == "ok":
            assert output.disposition == "speech"
            assert output.segments[0].text == "سفارش نرسیده"
        else:
            assert output.disposition == "incomplete" and not output.segments
            assert output.reason in {"asr_nonfinite_pcm", "asr_unexpected_decoder_prefix"}


@pytest.mark.parametrize(
    ("mode", "fault", "expected"),
    [
        ("taraneh", None, "fp16"),
        ("taraneh_cuda_small", None, "fp16"),
        ("taraneh_int8", None, "int8"),
        ("taraneh_nf4", None, "nf4"),
        ("taraneh_cpu", None, "fp32"),
        ("taraneh", "gpu_missing", "asr_cuda_unavailable"),
        ("taraneh", "oom", "asr_cuda_load_oom"),
        ("taraneh_cpu", "oom", "asr_cpu_oom"),
        ("taraneh_int8", "incompatible", "asr_quantization_unavailable"),
        ("taraneh_nf4", "unquantized", "asr_quantization_unavailable"),
        ("taraneh", "offloaded", "asr_bad_device_placement"),
    ],
)
def test_taraneh_modes_use_pinned_local_loader_and_verify_placement(
    tmp_path, monkeypatch, mode, fault, expected
):
    from types import SimpleNamespace as NS

    from support_ai.local_ml import asr
    from support_ai.providers import ProviderError

    class OOM(Exception):
        pass

    class Int8:
        pass

    class NF4:
        pass

    device = "cpu" if mode == "taraneh_cpu" else "cuda"
    dtype = "float32" if device == "cpu" else "float16"
    config = NS(
        forced_decoder_ids=[1, 2],
        decoder_start_token_id=500,
        lang_to_id={"<|fa|>": 501},
        task_to_id={"transcribe": 502},
        eos_token_id=50,
        no_timestamps_token_id=99,
    )
    threads = []

    def processor(path, *, local_files_only):
        assert path == str(tmp_path) and local_files_only
        return NS()

    def model(path, *, local_files_only, use_safetensors, **options):
        assert path == str(tmp_path) and local_files_only and use_safetensors
        assert options["device_map"] == {"": device}
        assert options["dtype"] == dtype
        if mode == "taraneh_int8":
            assert options["quantization_config"] == {"load_in_8bit": True}
        elif mode == "taraneh_nf4":
            assert options["quantization_config"] == {
                "load_in_4bit": True,
                "bnb_4bit_quant_type": "nf4",
                "bnb_4bit_use_double_quant": True,
                "bnb_4bit_compute_dtype": dtype,
            }
        else:
            assert "quantization_config" not in options
        if fault == "oom":
            raise OOM
        if fault == "incompatible":
            raise NotImplementedError
        placement = "cpu" if fault == "offloaded" else device
        mock = NS(
            generation_config=config,
            parameters=lambda: (NS(device=NS(type=placement)),),
            modules=lambda: () if fault == "unquantized" else (Int8(), NF4()),
        )
        return NS(eval=lambda: mock)

    modules = {
        "torch": NS(
            OutOfMemoryError=OOM,
            float32="float32",
            float16="float16",
            set_num_threads=threads.append,
            cuda=NS(
                is_available=lambda: fault != "gpu_missing",
                reset_peak_memory_stats=lambda: None,
                synchronize=lambda: None,
            ),
        ),
        "numpy": NS(),
        "transformers": NS(
            WhisperProcessor=NS(from_pretrained=processor),
            WhisperForConditionalGeneration=NS(from_pretrained=model),
            BitsAndBytesConfig=dict,
        ),
        "bitsandbytes": NS(nn=NS(Linear8bitLt=Int8, Linear4bit=NF4)),
    }
    monkeypatch.setattr(asr, "import_module", modules.__getitem__)
    if fault:
        with pytest.raises(ProviderError, match=expected):
            asr.Taraneh(tmp_path, mode)
    else:
        taraneh = asr.Taraneh(tmp_path, mode)
        assert taraneh.precision == expected and taraneh.device == device
        assert taraneh.prefix == [500, 501, 502] and config.forced_decoder_ids is None
        assert taraneh.timestamp_begin == 100 and taraneh.eos == 50
        assert threads == ([2] if device == "cpu" else [])
        assert taraneh.window_ms == (20_000 if mode == "taraneh_cuda_small" else asr.WINDOW_MS)
