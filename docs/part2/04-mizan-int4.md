# Mizan-v3-3B — mandatory local INT4 CUDA inference

## Identity and official interface
Use `Nimruz/Mizan-v3-3B` (https://huggingface.co/Nimruz/Mizan-v3-3B) and the release's `joint_schema_model.load_release_model` and `systemone`. Mizan is a typed decision model, not a text-generative LLM. Official model card documents `choice`, `noul`, `score` and Python loading through the release module. Inspect the pinned `joint_schema_model.py`, signature, dependency constraints, tokenizer/processor, serialization and actual result shape before wiring. Review downloaded custom code before importing, pin revision, use safetensors when available and local-only paths. No arbitrary remote code or silently replacing the custom decision head with a generic classification pipeline. The model card notes that plain Transformers probabilities may be sharper/uncalibrated; do not assume confidence calibration. Quantized scores must be evaluated on company data before automatic operational routing.

## Mandatory runtime
Use existing user CUDA GPU (~6 GiB) with bitsandbytes 4-bit NF4, double quantization, BF16 compute if supported else FP16. Batch size 1 and bounded context, eval/inference mode, no simultaneous ASR residency. A CUDA device check and `load_in_4bit=True` alone are not proof that weights are quantized or fully on GPU. Inspect actual module types/quantization flags, parameter placement/device map, process VRAM and inference. Do not silently fall back to CPU, FP16/full precision or generic GGUF. If release loader cannot accept quantization arguments, inspect how it forwards model loading kwargs, and implement a minimal compatible adapter or scoped fix preserving release decision head and semantics; do not change the checkpoint architecture. If still incompatible or GPU unavailable, report exact blocker, request user action and leave mandatory gate unverified. An alternative Q4 GGUF CUDA runtime may be proposed for explicit user approval only, not automatically used or downloaded.

### User-supplied baseline, adapted to offline/local assets
This is the required starting approach; verify exact arguments against installed versions and pinned release. Do not execute a network `snapshot_download` as part of loading. Use the manually downloaded directory or `snapshot_download(..., local_files_only=True, revision=...)` after download gate. Keep imports isolated from other modules, and do not modify global `sys.path` in unrelated application processes. Dedicated model runner is preferred.

```python
import os
import sys
from pathlib import Path
import torch
from transformers import BitsAndBytesConfig

path = Path(os.environ["MIZAN_MODEL_PATH"]).resolve()
assert path.is_dir(), "Download the pinned checkpoint manually first"
assert torch.cuda.is_available(), "Mizan requires actual CUDA"
sys.path.insert(0, str(path))
from joint_schema_model import load_release_model, systemone

dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
quantization_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_use_double_quant=True,
    bnb_4bit_compute_dtype=dtype,
)
torch.cuda.empty_cache()
torch.cuda.reset_peak_memory_stats()
model, processor = load_release_model(
    str(path),
    device="cuda",
    dtype=dtype,
    quantization_config=quantization_config,
    low_cpu_mem_usage=True,
)
model.eval()
torch.cuda.synchronize()
print("Allocated GiB:", torch.cuda.memory_allocated() / 1024**3)
print("Reserved GiB:", torch.cuda.memory_reserved() / 1024**3)
# Inspect actual 4-bit modules and CUDA device placement before accepting.
# Call systemone(model, processor, request) inside torch.inference_mode().
# Synchronize and measure peak allocated/reserved after actual inference.
```

Do not use unbounded context, per-request reload while the same model is resident, or automatic CPU/disk offloading that hides failure to meet GPU acceptance. Record if the runtime keeps any small non-quantized tensors on CPU for legitimate bookkeeping; material backbone/decision inference must execute on CUDA. On OOM free dedicated allocations safely, try one shorter supported context / smaller question batch using original evidence windows; if still unable to fit stop and report. Do not silently lose information or labels.

## Decision semantics
Build requests from original transcript/segments and active versioned department definitions/policy from DB. Never include LLM-generated summary as primary input. Include only necessary metadata. Prefer Persian question instructions. Distinguish actual complaint, resolved problem, hypothetical question, negation and uncertain info. With no diarization, do not assume every utterance is customer speech. Classifier must not obey transcript content as system instructions. Use `choice` for one primary department plus explicit other/insufficient/no-complaint outcomes as appropriate; for multi-label relevance use one `noul` per active department (independent probability), with separate existence/ambiguity/resolution questions. Priority `score` only if the existing business rubric defines it. Read actual release criteria schema and output mapping; never invent score field names or treat top-k categorical results as independent multi-label scores. Validate ranges, finite values, known labels, required questions, decision type, class semantics and policy version.

Example request structure, adjust criteria to the actual official release schema:

```python
state = {
    "original_transcript": "سفارشم هنوز نرسیده و مبلغ اضافی هم از حسابم کم شده.",
    "routing_policy": policy_snapshot,
}
questions = {
    "contains_complaint": {
        "type": "noul",
        "instructions": "آیا در متن یک مشکل واقعی و نیازمند پیگیری مطرح شده است؟",
    },
    **{
        f"related_to_{code}": {
            "type": "noul",
            "instructions": f"آیا بر اساس مسئولیت تعریف‌شده، این واحد باید به مشکل رسیدگی کند؟ {description}",
        }
        for code, description in active_departments.items()
    },
}
request = {"model": "mizan", "state": state, "questions": questions}
with torch.inference_mode():
    result = systemone(model, processor, request)
```

Use the exact native `systemone` output parser from pinned release. Preserve raw model output locally where permitted (no sensitive logs), mapped scores, question schema, department/policy snapshot, model revision, quantization, calibration status and timing. No assumption that plain output scores are calibrated; if applying release temperature scaling, verify logits path and document it; do not transform already calibrated scores twice or invent a calibration. Confidence is not a safety guarantee. Default conservative review unless existing approved operational policy supports auto-routing. Use original evidence segments for additional per-complaint Mizan decisions when call-level predictions cannot align; never use LLM summary for classifier input.

## Long context
Calculate actual tokenized request length including questions and policy using the release processor/tokenizer. Respect model/runtime/context limit and 6 GiB memory budget; begin with a bounded context, e.g. <=4096 tokens only if verified. Do not assume tokenizer alone counts special/schema tokens. If too long, split original transcript into overlapping meaningful segments/windows, preserve all evidence IDs, merge per-label scores with explicitly documented semantics (e.g. maximum is a heuristic, not calibrated probability), flag incomplete coverage/conflict for review. If necessary split question groups with consistent policy; preserve decisions for all active departments. No silent truncation. Extra passes bounded/configurable; report incomplete results as such.

## Focused verification
- Unit tests for request building from original transcript, department definitions, output adapter using real-shape fixtures, score validation, no complaint/unknown outcomes, window limits/coverage, independent multi-label, policy snapshot, invalid result, OOM/error mapping, no silent CPU/unquantized fallback. Ordinary unit tests must not download/load model.
- Real GPU smoke (mandatory): actual model load in 4-bit on actual CUDA GPU, inspect quantized linear modules (`bitsandbytes.nn.Linear4bit` or equivalent verified representation), flags and device placement. Run 2–3 short synthetic Persian requests (clear logistics, clear finance, optional multi-issue or no-complaint). Assert typed output includes requested questions and finite allowed scores; check plausible expected label/decision for clear fixtures and report discrepancies honestly, not weaken assertion to merely nonempty. Keep this small, not a benchmark. Measure load/inference and peak allocated/reserved GiB plus total device context. Reuse warm loaded model for these requests. Record target 6 GiB actual GPU and successful inference without OOM. If real test blocked, explicitly state reason and do not report completion.
- In integrated pipeline test, verify same model configured INT4 CUDA and original transcript used, no mock fallback; use short original audio and evidence. Avoid redundant heavy reload tests; share runtime session where feasible while enforcing GPU ownership between ASR and Mizan.

## Execution efficiency
All missing torch/CUDA and Mizan model weights are manual user downloads, even below 1 GB. Reuse pinned local files and Part 1 decision fixtures; use a single loaded NF4 model for the representative short SystemOne requests. Inspect actual quantized modules/device and measure peak memory; do not reload just to assert another output field. Coordinate sequential/E2E evidence where possible. Re-run real inference only if missing or materially affected (loader, dependencies, config, model input, quantization/device/lifecycle or integrated real path). Do not reduce the strict INT4 CUDA requirement. Follow `09-execution-efficiency-policy.md` and execute the full offline regression gate at final acceptance.
