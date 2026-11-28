from dataclasses import replace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from support_ai.persistence.storage import ObjectReference
from support_ai.providers import (
    SCENARIOS,
    AudioInput,
    Decision,
    Evidence,
    MockProviders,
    Outcome,
    Policy,
    ProviderError,
    Providers,
    Segment,
    Transcript,
    TranscriptInput,
    normalize_persian,
)

pytestmark = [pytest.mark.m09, pytest.mark.contract]


def audio(scenario="single_logistics"):
    return AudioInput(
        call_id=uuid4(),
        run_id=uuid4(),
        audio_id=uuid4(),
        reference=ObjectReference("synthetic", "calls/fixture"),
        duration_ms=200,
        scenario=scenario,
    )


def policy():
    return Policy(version=uuid4(), codes=("logistics", "finance", "sales"), threshold=0.8)


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_mock_scenarios_have_versioned_immutable_outputs(scenario):
    provider = MockProviders()
    media = audio(scenario)
    transcript = provider.transcribe(media)
    assert transcript == provider.transcribe(media)
    assert transcript.provenance.synthetic and transcript.provenance.model_version
    request = TranscriptInput(original=transcript, scenario=scenario, attempt=2)
    extraction = provider.extract(request)
    if scenario in {"permanent_failure", "slow_provider"}:
        with pytest.raises(ProviderError) as failure:
            provider.classify(request, policy())
        assert failure.value.retryable == (scenario == "slow_provider")
        return
    decision = provider.classify(request, policy())
    summary = provider.summarize(request, extraction)
    assert [item.extraction_id for item in summary.items] == [
        item.extraction_id for item in extraction.grounded_candidates(transcript)
    ]
    assert decision.outcome is not None
    assert decision.provenance.contract_version == "1"
    validity = [
        all(ref.valid_for(transcript) for ref in item.evidence) for item in extraction.items
    ]
    if scenario == "mixed_validation":
        assert validity == [True, False]
    else:
        assert validity == [scenario != "invalid_evidence"] * len(extraction.items)
    assert summary.valid_for(transcript, extraction)


def test_original_input_and_replacement_are_independent():
    original = MockProviders().transcribe(audio())
    request = TranscriptInput(original=original, scenario="single_logistics", attempt=1)
    original_json = request.model_dump_json()

    class Replacement:
        def classify(self, request, policy):
            assert request.model_dump_json() == original_json
            return MockProviders().classify(request, policy)

    fixture = MockProviders()
    first = fixture.extract(request)
    changed_summary = fixture.summarize(request, first).model_copy(update={"items": ()})
    assert not changed_summary.items
    rules = policy()
    registry = replace(Providers.mock_v1(), decision=Replacement())
    assert registry.decision.classify(request, rules) == fixture.classify(request, rules)
    assert registry.extraction.extract(request) == first
    assert registry.summary.summarize(request, first).valid_for(original, first)
    with pytest.raises(ValidationError):
        original.segments[0].text = "edited"


def test_timestamp_and_cross_transcript_reference_safety():
    original = MockProviders().transcribe(audio())
    segment = original.segments[0]
    data = original.model_dump()
    data["segments"] = [{**segment.model_dump(), "end_ms": 201}]
    with pytest.raises(ValidationError):
        Transcript.model_validate(data)
    with pytest.raises(ValidationError):
        Segment(**{**segment.model_dump(), "start_ms": segment.end_ms})
    assert Evidence(segment_id=segment.id, start=0, end=1).valid_for(original)
    assert not Evidence(segment_id=uuid4(), start=0, end=1).valid_for(original)
    assert not Evidence(segment_id=segment.id, start=0, end=len(segment.text) + 1).valid_for(
        original
    )
    assert normalize_persian("يك   كالا") == "یک کالا"


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.2, 1.1])
def test_decision_rejects_invalid_scores(bad):
    provider = MockProviders()
    transcript = provider.transcribe(audio())
    result = provider.classify(
        TranscriptInput(original=transcript, scenario="single_logistics", attempt=1), policy()
    )
    with pytest.raises(ValidationError):
        Decision.model_validate({**result.model_dump(), "scores": (("logistics", bad),)})
    with pytest.raises(ValidationError):
        Decision.model_validate(
            {**result.model_dump(), "kind": "categorical", "scores": (("logistics", 0.4),)}
        )
    assert result.outcome == Outcome.COMPLAINT


def test_transient_provider_fault_is_classified():
    provider = MockProviders()
    transcript = provider.transcribe(audio("transient_failure"))
    request = TranscriptInput(original=transcript, scenario="transient_failure", attempt=1)
    with pytest.raises(ProviderError) as fault:
        provider.classify(request, policy())
    assert fault.value.retryable and fault.value.code == "provider_unavailable"


def test_policy_binding_and_summary_references_are_validated():
    provider = MockProviders()
    original = provider.transcribe(audio("invalid_evidence"))
    request = TranscriptInput(original=original, scenario="invalid_evidence", attempt=1)
    rules = policy()
    decision = provider.classify(request, rules)
    assert decision.matches_policy(rules)
    assert not decision.matches_policy(policy())
    assert not decision.matches_policy(rules.model_copy(update={"codes": ("finance",)}))
    extraction = provider.extract(request)
    summary = provider.summarize(request, extraction)
    assert summary.valid_for(original, extraction)
    assert summary.items == ()
    from support_ai.providers import SummaryItem

    forged_item = SummaryItem(
        extraction_id=extraction.items[0].extraction_id,
        text="unsupported",
        evidence=extraction.items[0].evidence,
    )
    assert not summary.model_copy(update={"items": (forged_item,)}).valid_for(original, extraction)


def test_contradictory_transcript_text_is_invalid():
    original = MockProviders().transcribe(audio("multiple_complaints"))
    assert original.full_text == " ".join(segment.text for segment in original.segments)
    with pytest.raises(ValidationError):
        Transcript.model_validate({**original.model_dump(), "full_text": "متن متفاوت"})


@pytest.mark.parametrize("kind", ["multi_label", "categorical", "explicit"])
def test_unqualified_complaint_decision_is_invalid(kind):
    provider = MockProviders()
    original = provider.transcribe(audio())
    result = provider.classify(
        TranscriptInput(original=original, scenario="single_logistics", attempt=1), policy()
    )
    with pytest.raises(ValidationError):
        Decision.model_validate({**result.model_dump(), "kind": kind, "scores": ()})


def test_summary_requires_a_nonempty_source_reference():
    provider = MockProviders()
    original = provider.transcribe(audio())
    request = TranscriptInput(original=original, scenario="single_logistics", attempt=1)
    extraction = provider.extract(request)
    summary = provider.summarize(request, extraction)
    item = summary.items[0].model_copy(update={"evidence": ()})
    assert not summary.model_copy(update={"items": (item,)}).valid_for(original, extraction)
    with pytest.raises(ValidationError):
        type(item).model_validate(item.model_dump())
