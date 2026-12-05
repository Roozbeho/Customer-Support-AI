"""CPU-only provider seams and deterministic original-evidence fixtures."""

from dataclasses import dataclass
from enum import StrEnum
from math import isclose
from typing import Annotated, Literal, Protocol, Self
from unicodedata import normalize
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, model_validator

from support_ai.persistence.storage import ObjectReference

Score = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Text = Annotated[str, Field(min_length=1, max_length=16000)]
ShortText = Annotated[str, Field(min_length=1, max_length=500)]
Code = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")]


class ProviderError(Exception):
    def __init__(self, code: str, *, retryable: bool) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable


class Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Provenance(Model):
    provider: str
    model: str
    model_version: str
    model_revision: str | None = None
    prompt_version: str | None = None
    contract_version: str = "1"
    synthetic: bool


class AudioInput(Model):
    call_id: UUID
    run_id: UUID
    audio_id: UUID
    reference: ObjectReference
    duration_ms: int = Field(gt=0)
    scenario: Code


class Segment(Model):
    id: UUID
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)
    role: Literal["customer", "agent", "unknown"]
    text: Text
    confidence: Score | None = None

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if self.start_ms >= self.end_ms:
            raise ValueError("segment has empty or reversed coordinates")
        return self


class Transcript(Model):
    id: UUID
    call_id: UUID
    run_id: UUID
    audio_id: UUID
    duration_ms: int = Field(gt=0)
    language: str = "fa"
    full_text: Text
    segments: tuple[Segment, ...] = Field(min_length=1, max_length=1000)
    provenance: Provenance

    @model_validator(mode="after")
    def check_segments(self) -> Self:
        identifiers = {segment.id for segment in self.segments}
        starts = [segment.start_ms for segment in self.segments]
        if len(identifiers) != len(self.segments) or starts != sorted(starts):
            raise ValueError("segment identities and order are invalid")
        if any(segment.end_ms > self.duration_ms for segment in self.segments):
            raise ValueError("segment exceeds original audio duration")
        if self.full_text != " ".join(segment.text for segment in self.segments):
            raise ValueError("transcript text must join original segments in order")
        return self


class TranscriptInput(Model):
    original: Transcript
    scenario: Code
    attempt: int = Field(ge=1)


class Policy(Model):
    version: UUID
    codes: tuple[Code, ...]
    threshold: Score

    @model_validator(mode="after")
    def check_unique_codes(self) -> Self:
        if len(set(self.codes)) != len(self.codes):
            raise ValueError("duplicate policy department code")
        return self


class Outcome(StrEnum):
    COMPLAINT = "complaint"
    NO_COMPLAINT = "no_complaint"
    UNKNOWN = "unknown"
    INSUFFICIENT_INFORMATION = "insufficient_information"


class Decision(Model):
    transcript_id: UUID
    policy_version: UUID
    kind: Literal["multi_label", "categorical", "explicit"] = "multi_label"
    outcome: Outcome
    scores: tuple[tuple[Code, Score], ...] = ()
    requires_review: bool = False
    priority: int | None = Field(default=None, ge=1, le=5)
    provenance: Provenance

    @model_validator(mode="after")
    def check_score_semantics(self) -> Self:
        if len({code for code, _ in self.scores}) != len(self.scores):
            raise ValueError("duplicate decision code")
        if self.kind == "categorical" and not isclose(
            sum(score for _, score in self.scores), 1, abs_tol=1e-6
        ):
            raise ValueError("categorical scores must sum to one")
        if self.kind == "explicit" and self.scores:
            raise ValueError("explicit outcomes carry no scores")
        if self.outcome != Outcome.COMPLAINT and self.kind != "explicit":
            raise ValueError("non-complaint outcomes must be explicit")
        if (
            self.outcome == Outcome.COMPLAINT
            and not self.scores
            and (self.kind != "explicit" or not self.requires_review)
        ):
            raise ValueError("complaint decisions require scores or explicit review")
        return self

    def matches_policy(self, policy: Policy) -> bool:
        return self.policy_version == policy.version and all(
            code in policy.codes for code, _ in self.scores
        )


class Evidence(Model):
    segment_id: UUID
    start: int = Field(ge=0)
    end: int = Field(gt=0)

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if self.start >= self.end:
            raise ValueError("empty or reversed evidence span")
        return self

    def valid_for(self, transcript: Transcript) -> bool:
        return any(
            segment.id == self.segment_id and self.end <= len(segment.text)
            for segment in transcript.segments
        )


class Candidate(Model):
    extraction_id: UUID
    title: ShortText
    requested_action: ShortText | None = None
    resolved: bool = False
    evidence: tuple[Evidence, ...] = Field(min_length=1, max_length=20)


class Extraction(Model):
    transcript_id: UUID
    items: tuple[Candidate, ...] = Field(max_length=30)
    provenance: Provenance

    @model_validator(mode="after")
    def check_ids(self) -> Self:
        if len({item.extraction_id for item in self.items}) != len(self.items):
            raise ValueError("duplicate extraction ID")
        return self

    def grounded_candidates(self, original: Transcript) -> tuple[Candidate, ...]:
        return tuple(
            candidate
            for candidate in self.items
            if all(ref.valid_for(original) for ref in candidate.evidence)
        )


class SummaryItem(Model):
    extraction_id: UUID
    text: ShortText
    evidence: tuple[Evidence, ...] = Field(min_length=1, max_length=20)


class CallHighlight(Model):
    text: Annotated[str, Field(min_length=3, max_length=500)]
    evidence: Evidence


class Summary(Model):
    transcript_id: UUID
    items: tuple[SummaryItem, ...]
    provenance: Provenance
    highlights: tuple[CallHighlight, ...] = Field(default=(), max_length=5)

    def valid_for(self, original: Transcript, extraction: Extraction) -> bool:
        expected = {
            item.extraction_id: item.evidence for item in extraction.grounded_candidates(original)
        }
        segments = {segment.id: segment.text for segment in original.segments}
        return (
            self.transcript_id == original.id == extraction.transcript_id
            and len(self.items) == len(expected)
            and {item.extraction_id for item in self.items} == expected.keys()
            and all(
                bool(item.evidence)
                and set(item.evidence) <= set(expected[item.extraction_id])
                and all(ref.valid_for(original) for ref in item.evidence)
                for item in self.items
            )
            and all(
                highlight.evidence.valid_for(original)
                and highlight.text
                == segments[highlight.evidence.segment_id][
                    highlight.evidence.start : highlight.evidence.end
                ]
                for highlight in self.highlights
            )
        )


class SpeechRecognitionProvider(Protocol):
    def transcribe(self, request: AudioInput) -> Transcript: ...


class DecisionModelProvider(Protocol):
    def classify(self, request: TranscriptInput, policy: Policy) -> Decision: ...


class InformationExtractionProvider(Protocol):
    def extract(self, request: TranscriptInput) -> Extraction: ...


class SummarizationProvider(Protocol):
    def summarize(self, request: TranscriptInput, extraction: Extraction) -> Summary: ...


@dataclass(frozen=True, slots=True)
class Providers:
    asr: SpeechRecognitionProvider
    decision: DecisionModelProvider
    extraction: InformationExtractionProvider
    summary: SummarizationProvider

    @classmethod
    def mock_v1(cls) -> "Providers":
        adapter = MockProviders()
        return cls(adapter, adapter, adapter, adapter)


SCENARIOS = (
    "no_complaint",
    "single_logistics",
    "single_finance",
    "multiple_complaints",
    "multiple_departments",
    "low_confidence",
    "unknown",
    "insufficient_information",
    "resolved",
    "invalid_evidence",
    "mixed_validation",
    "disagreement",
    "transient_failure",
    "permanent_failure",
    "slow_provider",
    "duplicate_result",
)
LOGISTICS = "سفارش من با تأخیر رسیده است."
FINANCE = "مبلغ از حساب من کم شده ولی بازپرداخت نشده است."
SUPPORTING = "برای پیگیری سفارش، شماره فروش را هم بررسی کنید."
NO_COMPLAINT = "از پیگیری شما متشکرم، مشکلی وجود ندارد."
_ARABIC_VARIANTS = str.maketrans("يك", "یک")


def normalize_persian(text: str) -> str:
    return " ".join(normalize("NFKC", text).translate(_ARABIC_VARIANTS).split())


def _provenance(component: str) -> Provenance:
    return Provenance(
        provider="support_ai.mock",
        model=f"mock-{component}",
        model_version="1.0.0",
        model_revision="mock-v1",
        prompt_version="1" if component in {"extraction", "summary"} else None,
        synthetic=True,
    )


def fixture_department(segment: Segment) -> Code | None:
    if segment.text == LOGISTICS:
        return "logistics"
    if segment.text == FINANCE:
        return "finance"
    return None


class MockProviders:
    def transcribe(self, request: AudioInput) -> Transcript:
        scenario = request.scenario
        phrases = {
            "no_complaint": (NO_COMPLAINT,),
            "single_finance": (FINANCE,),
            "multiple_complaints": (LOGISTICS, FINANCE),
            "mixed_validation": (LOGISTICS, FINANCE),
            "multiple_departments": (LOGISTICS, SUPPORTING),
            "insufficient_information": ("برای بررسی، توضیحات بیشتری نیاز است.",),
        }.get(scenario, (LOGISTICS,))
        identifier = uuid5(request.run_id, "original-transcript")
        duration = request.duration_ms
        segments = tuple(
            Segment(
                id=uuid5(identifier, str(index)),
                text=text,
                start_ms=min(duration - 1, index * duration // len(phrases)),
                end_ms=max(1, (index + 1) * duration // len(phrases)),
                role="customer",
                confidence=0.99,
            )
            for index, text in enumerate(phrases)
        )
        return Transcript(
            id=identifier,
            call_id=request.call_id,
            run_id=request.run_id,
            audio_id=request.audio_id,
            duration_ms=duration,
            full_text=" ".join(phrases),
            segments=segments,
            provenance=_provenance("asr"),
        )

    def classify(self, request: TranscriptInput, policy: Policy) -> Decision:
        scenario = request.scenario
        if scenario == "permanent_failure":
            raise ProviderError("provider_invalid_output", retryable=False)
        if scenario == "slow_provider":
            raise ProviderError("provider_timeout", retryable=True)
        if scenario == "transient_failure" and request.attempt == 1:
            raise ProviderError("provider_unavailable", retryable=True)
        outcomes = {
            "no_complaint": Outcome.NO_COMPLAINT,
            "disagreement": Outcome.NO_COMPLAINT,
            "unknown": Outcome.UNKNOWN,
            "insufficient_information": Outcome.INSUFFICIENT_INFORMATION,
        }
        outcome = outcomes.get(scenario, Outcome.COMPLAINT)
        codes = tuple(
            dict.fromkeys(
                code
                for segment in request.original.segments
                if (code := fixture_department(segment)) is not None
            )
        )
        scores = tuple((code, 0.56 if scenario == "low_confidence" else 0.96) for code in codes)
        if scenario == "multiple_departments":
            scores += (("sales", 0.86),)
        if outcome != Outcome.COMPLAINT:
            scores = ()
        return Decision(
            transcript_id=request.original.id,
            policy_version=policy.version,
            kind="multi_label" if outcome == Outcome.COMPLAINT else "explicit",
            outcome=outcome,
            scores=scores,
            requires_review=outcome in {Outcome.UNKNOWN, Outcome.INSUFFICIENT_INFORMATION},
            priority=2 if outcome == Outcome.COMPLAINT else None,
            provenance=_provenance("decision"),
        )

    def extract(self, request: TranscriptInput) -> Extraction:
        original = request.original
        items = []
        for segment in original.segments:
            department = fixture_department(segment)
            if department is None:
                continue
            identifier = uuid5(original.id, f"candidate/{segment.id}")
            reference = (
                uuid5(original.id, "foreign-segment")
                if request.scenario == "invalid_evidence"
                or (request.scenario == "mixed_validation" and department == "finance")
                else segment.id
            )
            items.append(
                Candidate(
                    extraction_id=identifier,
                    title=segment.text,
                    requested_action="پیگیری درخواست مشتری",
                    resolved=request.scenario == "resolved",
                    evidence=(Evidence(segment_id=reference, start=0, end=len(segment.text)),),
                )
            )
        return Extraction(
            transcript_id=original.id,
            items=tuple(items),
            provenance=_provenance("extraction"),
        )

    def summarize(self, request: TranscriptInput, extraction: Extraction) -> Summary:
        if extraction.transcript_id != request.original.id:
            raise ProviderError("invalid_summary_source", retryable=False)
        return Summary(
            transcript_id=request.original.id,
            items=tuple(
                SummaryItem(
                    extraction_id=item.extraction_id,
                    text=(
                        f"بازنویسی آزمایشی: {item.title}"
                        if request.scenario == "duplicate_result"
                        else f"خلاصهٔ آزمایشی: {item.title}"
                    )[:500],
                    evidence=item.evidence,
                )
                for item in extraction.grounded_candidates(request.original)
            ),
            provenance=_provenance("summary"),
        )
