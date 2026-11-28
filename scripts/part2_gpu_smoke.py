"""Run the real local models in sequence on one approved synthetic WAV."""

import argparse
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

from support_ai.local_ml.asr_contract import AsrOutput
from support_ai.local_ml.mizan_contract import Choice, MizanOutput
from support_ai.local_ml.ownership import gpu_processes, gpu_uuid
from support_ai.local_ml.wire import Audio, Classify, Department, Request, SourceSegment, call
from support_ai.media import inspect_audio
from support_ai.providers import normalize_persian

DEPARTMENTS = (
    Department(code="logistics", description="پیگیری ارسال مرسوله، زمان تحویل و نرسیدن سفارش"),
    Department(
        code="finance", description="رسیدگی به مبلغ کسرشده، اضافه پرداخت، صورتحساب و استرداد وجه"
    ),
)


def verify_shipping(output: AsrOutput, duration_ms: int) -> None:
    """Check the essential meaning of the approved delivery fixture."""
    assert output.disposition == "speech" and output.segments
    assert output.load_seconds > 0 and output.inference_seconds > 0
    assert output.device != "cuda" or (
        0 < (output.peak_allocated_bytes or 0) <= (output.peak_reserved_bytes or 0)
    )
    previous_end = 0
    for segment in output.segments:
        assert previous_end <= segment.start_ms < segment.end_ms <= duration_ms
        if segment.time_source == "whisper_timestamp":
            # A last decoder offset can be clamped to the recording end.
            assert segment.start_ms % 20 == 0
        previous_end = segment.end_ms
    text = normalize_persian(" ".join(segment.text for segment in output.segments))
    assert len(re.findall(r"[آ-ی]", text)) >= 12
    assert re.search(r"سفارش|مرسوله|بسته", text), "Missing the order or delivery subject"
    assert re.search(
        r"نرسید[ه]?|به دست.{0,12}نرسید|تحویل (?:نداد|نگرفت|نشده)|دریافت نکرد",
        text,
    ), "Missing the unresolved non-delivery complaint"


def classify(socket: Path, segments: tuple[SourceSegment, ...], expected: str) -> None:
    received = call(
        socket,
        Request(
            deadline=time.monotonic() + 150,
            body=Classify(segments=segments, departments=DEPARTMENTS),
        ),
    )
    output = MizanOutput.model_validate_json(json.dumps(received))
    print(output.model_dump_json(indent=2), flush=True)
    assert output.device == "cuda" and output.precision == "nf4_double_quant"
    assert output.head_executed and output.cuda_modules > 0
    assert not output.incomplete and len(output.passes) == 1
    primary = output.passes[0].result.answers["primary"]
    assert isinstance(primary, Choice) and primary.choice == expected


def snapshot(device: str, label: str) -> set[int]:
    processes = gpu_processes(device)
    result = subprocess.run(
        [
            "/usr/bin/nvidia-smi",
            "-i",
            device,
            "--query-gpu=memory.total,memory.used,memory.free",
            "--format=csv,noheader",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    )
    print(
        f"{label}: total, used, free = {result.stdout.strip()}, compute PIDs = {sorted(processes)}",
        flush=True,
    )
    return processes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio", required=True, type=Path)
    parser.add_argument("--socket", required=True, type=Path)
    parser.add_argument("--gpu-index", type=int, default=0)
    parser.add_argument("--asr-only", action="store_true")
    args = parser.parse_args()
    device = gpu_uuid(args.gpu_index)
    assert not snapshot(device, "Before inference"), "GPU already has a compute process"
    with args.audio.open("rb") as clip:
        digest = hashlib.file_digest(clip, "sha256").hexdigest()
        media = inspect_audio(clip, args.audio.name, "audio/wav", 15)
        request = Request(
            deadline=time.monotonic() + 150,
            body=Audio(
                size=args.audio.stat().st_size, sha256=digest, duration_ms=media.duration_ms
            ),
        )
        print(f"Synthetic input SHA-256 {digest}, duration {media.duration_ms} ms", flush=True)
        received = call(args.socket, request, audio=clip)
    output = AsrOutput.model_validate_json(json.dumps(received))
    print(output.model_dump_json(indent=2), flush=True)
    verify_shipping(output, media.duration_ms)
    print("Taraneh preserved the unresolved delivery complaint.", flush=True)
    asr = snapshot(device, "After Taraneh")
    if args.asr_only:
        return
    if output.device == "cuda":
        assert len(asr) == 1
    segments = tuple(
        SourceSegment(id=str(index), text=segment.text)
        for index, segment in enumerate(output.segments)
    )
    classify(args.socket, segments, "logistics")
    mizan = snapshot(device, "After switching to Mizan")
    assert len(mizan) == 1 and mizan.isdisjoint(asr)
    classify(
        args.socket,
        (
            SourceSegment(
                id="billing",
                text="هزینه سفارش دوبار از حسابم کم شده است. لطفاً مبلغ اضافی را برگردانید.",
            ),
        ),
        "finance",
    )
    assert snapshot(device, "After warm Mizan finance request") == mizan


if __name__ == "__main__":
    main()
