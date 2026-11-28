import json
import math

import pytest

from support_ai.local_ml.mizan import audit_nf4, plan, questions, validate_result
from support_ai.local_ml.wire import Classify, Department, SourceSegment

pytestmark = pytest.mark.unit


def body(text="من سفارش دادم ولی هنوز نرسیده."):
    return Classify(
        segments=(SourceSegment(id="s1", text=text),),
        departments=(
            Department(code="logistics", description="پیگیری تحویل سفارش"),
            Department(code="finance", description="رسیدگی به پرداخت و صورتحساب"),
        ),
    )


def response(schema):
    criteria = sorted(schema["primary"]["criteria"])
    scores = dict.fromkeys(criteria, 0.01)
    scores["logistics"] = 1.0 - 0.01 * (len(criteria) - 1)
    answers = {key: {"type": "noul", "noul": 0.1} for key in schema if key != "primary"}
    answers["primary"] = {
        "type": "choice",
        "choice": "logistics",
        "confidence": scores["logistics"],
        "probabilities": scores,
    }
    return {
        "model": "mizan",
        "answers": answers,
        "usage": {"input_tokens": 400, "output_tokens": 0},
    }


def test_questions_receive_only_original_transcript_and_policy():
    original = body()
    [(request, spans, length)] = list(plan(original, lambda _: 400, 4096))
    assert request["state"]["original_segments"][0]["text"] == original.segments[0].text
    assert set(request["questions"]["primary"]["criteria"]) == {
        "finance",
        "logistics",
        "outcome:no_complaint",
        "outcome:other",
        "outcome:insufficient",
    }
    assert request["questions"]["department_finance"]["type"] == "noul"
    assert (spans[0].id, spans[0].start, spans[0].end) == ("s1", 0, len(original.segments[0].text))
    assert length == 400


def test_windowing_preserves_code_point_coverage_in_native_preflight():
    original = body("الفبپ" * 800)

    def count(request):
        return len(json.dumps(request, ensure_ascii=False))

    windows = list(plan(original, count, 1700))
    assert len(windows) > 2
    all_questions = set(questions(original))
    chunks = {key: [] for key in all_questions}
    for request, spans, tokens in windows:
        assert tokens == count(request) <= 1700
        for key in request["questions"]:
            for span in spans:
                chunks[key].append(original.segments[0].text[span.start : span.end])
    assert all("".join(parts) == original.segments[0].text for parts in chunks.values())


def test_native_result_retains_choice_and_independent_scores():
    schema = questions(body())
    raw = response(schema)
    result = validate_result(raw, schema, 400)
    assert result.answers["primary"].choice == "logistics"
    assert result.answers["department_finance"].noul == 0.1


@pytest.mark.parametrize(
    "drift", ["length", "question", "nan", "wrong_choice", "model", "unknown_label"]
)
def test_native_result_rejects_malformed_data(drift):
    schema = questions(body())
    raw = response(schema)
    if drift == "length":
        raw["usage"]["input_tokens"] = 399
    elif drift == "question":
        del raw["answers"]["resolved"]
    elif drift == "nan":
        raw["answers"]["resolved"]["noul"] = math.nan
    elif drift == "wrong_choice":
        raw["answers"]["primary"]["choice"] = "finance"
    elif drift == "model":
        raw["model"] = "other"
    else:
        raw["answers"]["primary"]["probabilities"]["unexpected"] = 0
    with pytest.raises(ValueError):
        validate_result(raw, schema, 400)


def test_full_precision_and_offloaded_weights_are_rejected():
    from types import SimpleNamespace as NS

    cuda = NS(type="cuda", index=0)
    dense = NS(device=cuda, ndim=2, dtype="bf16", is_cuda=True)
    backbone = NS(
        hf_device_map={"": "cuda:0"},
        get_output_embeddings=lambda: NS(weight=dense),
        modules=lambda: (),
    )
    model = NS(language_model=backbone, parameters=lambda: (dense,))
    with pytest.raises(ValueError, match="no initialized Linear4bit"):
        audit_nf4(model, object, "bf16")
    model.parameters = lambda: (NS(device=NS(type="cpu", index=None)),)
    with pytest.raises(ValueError, match="outside CUDA"):
        audit_nf4(model, object, "bf16")


def test_single_device_loader_without_hf_map_requires_material_nf4_state():
    from types import SimpleNamespace as NS

    class Linear:
        weight = NS(
            is_cuda=True,
            quant_state=NS(
                quant_type="nf4",
                nested=True,
                absmax=NS(is_cuda=True),
                state2=NS(absmax=NS(is_cuda=True)),
            ),
        )

    dense = NS(device=NS(type="cuda", index=0), ndim=2, dtype="bf16", is_cuda=True)
    backbone = NS(get_output_embeddings=lambda: NS(weight=dense), modules=lambda: (Linear(),))
    model = NS(language_model=backbone, parameters=lambda: (dense,))
    assert audit_nf4(model, Linear, "bf16") == (1, "parameters")
    backbone.hf_device_map = {"": "cpu"}
    with pytest.raises(ValueError, match="unexpected"):
        audit_nf4(model, Linear, "bf16")


def test_valid_catalog_shape_and_reserved_like_department_code():
    from types import SimpleNamespace

    from support_ai.real_pipeline import department_snapshot

    snapshot = {
        "departments": [
            {
                "code": code,
                "description": "د" * 4000,
                "responsibilities": "شرح مسئولیت",
                "routing_instructions": "راهنمای ارجاع",
            }
            for code in ["insufficient", *(f"dept{i}" for i in range(99))]
        ]
    }
    projected = department_snapshot(SimpleNamespace(snapshot=snapshot))
    request = Classify(segments=body().segments, departments=projected)
    native = questions(request)
    assert len(request.departments) == 100
    assert "شرح مسئولیت" in native["primary"]["criteria"]["insufficient"]
    assert "راهنمای ارجاع" in native["department_insufficient"]["instructions"]
    assert "outcome:insufficient" in native["primary"]["criteria"]


@pytest.mark.parametrize(
    ("confidence", "complaint", "ambiguous", "resolved", "incomplete", "cleared"),
    [
        (0.35, 0.49, 0.99, 0.02, False, False),
        (0.90, 0.05, 0.90, 0.02, False, False),
        (0.90, 0.05, 0.05, 0.80, False, False),
        (0.90, 0.05, 0.05, 0.02, True, False),
        (0.90, 0.05, 0.05, 0.02, False, True),
    ],
)
def test_negative_requires_confident_complete_unambiguous_agreement(
    confidence, complaint, ambiguous, resolved, incomplete, cleared
):
    from types import SimpleNamespace
    from uuid import uuid4

    from support_ai.local_ml.mizan_contract import MizanOutput, Pass
    from support_ai.providers import Outcome
    from support_ai.real_pipeline import map_decision

    schema = questions(body())
    raw = response(schema)
    primary = raw["answers"]["primary"]
    primary["choice"] = "outcome:no_complaint"
    primary["confidence"] = confidence
    probabilities = primary["probabilities"]
    for label in probabilities:
        probabilities[label] = (
            confidence
            if label == primary["choice"]
            else (1 - confidence) / (len(probabilities) - 1)
        )
    for key, value in (("complaint", complaint), ("ambiguous", ambiguous), ("resolved", resolved)):
        raw["answers"][key]["noul"] = value
    output = MizanOutput(
        passes=(
            Pass(source=(), question_ids=tuple(schema), result=validate_result(raw, schema, 400)),
        ),
        incomplete=incomplete,
        compute="bf16",
        device_map_evidence="parameters",
        cuda_modules=1,
        head_executed=True,
        load_seconds=1.0,
        inference_seconds=1.0,
        peak_allocated_bytes=1,
        peak_reserved_bytes=2,
    )
    decision, _ = map_decision(SimpleNamespace(id=uuid4()), uuid4(), output)
    assert (decision.outcome == Outcome.NO_COMPLAINT) is cleared
    assert decision.requires_review is not cleared


def test_oversized_unicode_request_routes_to_review_before_runner(monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4

    from support_ai import real_pipeline
    from support_ai.providers import Outcome
    from support_ai.settings import Settings

    segments = tuple(SimpleNamespace(id=uuid4(), text="😀" * 10_000) for _ in range(14))
    original = SimpleNamespace(id=uuid4(), segments=segments)
    monkeypatch.setattr(
        real_pipeline, "call", lambda *_a, **_kw: pytest.fail("unexpected dispatch")
    )
    decision, primary, output = real_pipeline.Runtime(Settings()).classify(
        original, body().departments, uuid4(), 10.0, lambda: False
    )
    assert decision.outcome == Outcome.INSUFFICIENT_INFORMATION and decision.requires_review
    assert primary is None and output is None


def test_alignment_reads_neighboring_original_spans_at_evidence_boundary():
    from types import SimpleNamespace
    from uuid import uuid4

    from support_ai.providers import Candidate, Evidence
    from support_ai.real_pipeline import original_sources

    segments = tuple(
        SimpleNamespace(id=uuid4(), text=text)
        for text in (
            "ابتدا درباره سفارش صحبت کردم",
            "هنوز به دستم نرسیده",
            "منظورم همان مرسوله است",
            "این قسمت خارج از زمینه نزدیک است",
        )
    )
    evidence = Evidence(segment_id=segments[1].id, start=0, end=8)
    complaint = Candidate(extraction_id=uuid4(), title="تأخیر", evidence=(evidence,))
    bounded = original_sources(SimpleNamespace(segments=segments), complaint)
    assert tuple(segment.id for segment in bounded) == tuple(str(s.id) for s in segments[:3])
    assert tuple(segment.text for segment in bounded) == tuple(s.text for s in segments[:3])


@pytest.mark.parametrize("scenario", ["ok", "pass_limit", "encoding_bound", "invalid", "oom"])
def test_native_dispatch_reports_coverage_and_typed_failures(monkeypatch, scenario):
    import time
    from types import SimpleNamespace as NS

    import support_ai.local_ml.mizan as adapter
    from support_ai.providers import ProviderError

    class OutOfMemoryError(Exception):
        pass

    hooks = []
    removed = []

    def register(callback):
        hooks.append(callback)
        return NS(remove=lambda: removed.append(True))

    def infer(model, processor, request, *, max_length):
        assert max_length == 4096
        if scenario == "oom":
            raise OutOfMemoryError
        hooks[0]()
        result = response(request["questions"])
        if scenario == "invalid":
            result["answers"]["complaint"]["noul"] = math.nan
        return result

    def encode(*args, **kwargs):
        if scenario == "encoding_bound":
            raise ValueError("fixture schema too large")
        return NS(input_ids=[0] * 400)

    runtime = adapter.Mizan.__new__(adapter.Mizan)
    runtime.model = NS(head=NS(register_forward_hook=register))
    runtime.processor = NS(tokenizer=object())
    runtime.release = NS(systemone=infer, encode_record=encode)
    runtime.limit = 4096
    runtime.compute = "bf16"
    runtime.device_evidence = "parameters"
    runtime.cuda_modules = 2
    runtime.load_seconds = 1.0
    runtime.torch = NS(
        OutOfMemoryError=OutOfMemoryError,
        cuda=NS(
            synchronize=lambda: None, max_memory_allocated=lambda: 1, max_memory_reserved=lambda: 2
        ),
    )
    if scenario == "pass_limit":
        monkeypatch.setattr(adapter, "MAX_PASSES", 0)
    try:
        if scenario in {"invalid", "oom"}:
            code = {
                "invalid": "mizan_invalid_result",
                "oom": "mizan_cuda_inference_oom",
            }[scenario]
            with pytest.raises(ProviderError, match=code):
                runtime(body(), time.monotonic() + 1)
        else:
            output = runtime(body(), time.monotonic() + 1)
            if scenario == "ok":
                assert output.head_executed and not output.incomplete
                assert output.passes[0].question_schema["primary"]
                assert output.passes[0].source[0].id == "s1"
            else:
                assert output.incomplete and not output.passes
                assert output.incomplete_reason in {"mizan_pass_limit", "mizan_context_bound"}
    finally:
        assert removed == [True]


@pytest.mark.parametrize("fault", [None, "cuda_missing", "multiple_devices", "oom", "incompatible"])
def test_mizan_loader_requires_cuda_and_native_offline_nf4(tmp_path, monkeypatch, fault):
    from types import SimpleNamespace as NS

    from support_ai.local_ml import mizan
    from support_ai.providers import ProviderError

    class OOM(Exception):
        pass

    class Linear4bit:
        weight = NS(
            is_cuda=True,
            quant_state=NS(
                quant_type="nf4",
                nested=True,
                absmax=NS(is_cuda=True),
                state2=NS(absmax=NS(is_cuda=True)),
            ),
        )

    dense = NS(device=NS(type="cuda", index=0), ndim=2, dtype="bf16", is_cuda=True)
    backbone = NS(get_output_embeddings=lambda: NS(weight=dense), modules=lambda: (Linear4bit(),))
    model = NS(language_model=backbone, parameters=lambda: (dense,))
    processor = NS(tokenizer=object())
    loads = []

    def load(path, **options):
        loads.append(path)
        assert path == str(tmp_path)
        assert options["device"] == "cuda:0" and options["dtype"] == "bf16"
        assert options["local_files_only"] and options["use_safetensors"]
        assert options["quantization_config"] == {
            "load_in_4bit": True,
            "bnb_4bit_quant_type": "nf4",
            "bnb_4bit_use_double_quant": True,
            "bnb_4bit_compute_dtype": "bf16",
            "llm_int8_skip_modules": ["lm_head"],
        }
        if fault == "oom":
            raise OOM
        if fault == "incompatible":
            raise ValueError("unsupported fixture")
        return model, processor

    modules = {
        "torch": NS(
            bfloat16="bf16",
            float16="fp16",
            OutOfMemoryError=OOM,
            cuda=NS(
                is_available=lambda: fault != "cuda_missing",
                device_count=lambda: 2 if fault == "multiple_devices" else 1,
                is_bf16_supported=lambda: True,
                reset_peak_memory_stats=lambda: None,
                synchronize=lambda: None,
            ),
        ),
        "bitsandbytes": NS(nn=NS(Linear4bit=Linear4bit)),
        "transformers": NS(BitsAndBytesConfig=dict),
    }
    monkeypatch.setattr(mizan, "import_module", modules.__getitem__)
    monkeypatch.setattr(mizan, "load_release", lambda _: NS(load_release_model=load))
    if fault:
        expected = {
            "cuda_missing": "mizan_cuda_unavailable",
            "multiple_devices": "mizan_cuda_unavailable",
            "oom": "mizan_cuda_load_oom",
            "incompatible": "mizan_nf4_incompatible",
        }
        with pytest.raises(ProviderError, match=expected[fault]):
            mizan.Mizan(tmp_path, "mizan")
        assert len(loads) == (0 if fault in {"cuda_missing", "multiple_devices"} else 1)
    else:
        runtime = mizan.Mizan(tmp_path, "mizan_short")
        assert runtime.compute == "bf16"
        assert (runtime.cuda_modules, runtime.device_evidence) == (1, "parameters")
        assert runtime.limit == mizan.SHORT_LIMIT
        assert loads == [str(tmp_path)]
