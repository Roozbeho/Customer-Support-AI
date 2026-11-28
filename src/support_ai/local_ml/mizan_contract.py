"""Typed SystemOne projection and original-segment coverage."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, JsonValue, model_validator

from support_ai.local_ml.wire import WireModel

Probability = Annotated[float, Field(ge=0, le=1)]
MODEL = "mizan"


class Noul(WireModel):
    type: Literal["noul"]
    noul: Probability


class Choice(WireModel):
    type: Literal["choice"]
    choice: str
    confidence: Probability
    probabilities: dict[str, Probability]

    @model_validator(mode="after")
    def check_distribution(self) -> Self:
        values = self.probabilities
        tolerance = len(values) * 0.00005 + 0.00001
        if (
            self.choice not in values
            or abs(sum(values.values()) - 1) > tolerance
            or abs(values[self.choice] - self.confidence) > 0.0001
            or max(values.values()) - self.confidence > 0.0001
        ):
            raise ValueError("inconsistent native categorical scores")
        return self


Answer = Annotated[Noul | Choice, Field(discriminator="type")]


class Usage(WireModel):
    input_tokens: Annotated[int, Field(gt=0)]
    output_tokens: Literal[0]


class SystemOne(WireModel):
    model: Literal["mizan"]
    answers: dict[str, Answer]
    usage: Usage


class SourceSpan(WireModel):
    id: str
    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(gt=0)]


class Pass(WireModel):
    source: tuple[SourceSpan, ...]
    question_ids: tuple[str, ...]
    result: SystemOne
    question_schema: dict[str, JsonValue] = Field(default_factory=dict)


class MizanOutput(WireModel):
    passes: tuple[Pass, ...]
    incomplete: bool
    device: Literal["cuda"] = "cuda"
    precision: Literal["nf4_double_quant"] = "nf4_double_quant"
    compute: Literal["bf16", "fp16"]
    device_map_evidence: Literal["loader_and_parameters", "parameters"]
    cuda_modules: Annotated[int, Field(gt=0)]
    head_executed: bool
    load_seconds: Annotated[float, Field(ge=0)]
    inference_seconds: Annotated[float, Field(ge=0)]
    peak_allocated_bytes: Annotated[int, Field(gt=0)]
    peak_reserved_bytes: Annotated[int, Field(gt=0)]
    context_limit: int | None = None
    incomplete_reason: str | None = None
    fallback_reason: str | None = None
