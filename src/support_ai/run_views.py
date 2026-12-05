"""Allowlisted call/run and complaint revision projections."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from sqlalchemy import Integer, Select, and_, insert, select, type_coerce
from sqlalchemy.ext.asyncio import AsyncSession

from support_ai.auth import CurrentPrincipal
from support_ai.catalog import (
    MANAGERS,
    PAGE_ERRORS,
    Page,
    PageCursor,
    PageSize,
    decode_ordinal,
    history_context,
    history_snapshot,
    ordinal_cursor,
)
from support_ai.errors import ApiError
from support_ai.persistence.schema_v1 import (
    audit_logs,
    complaint_evidence,
    complaint_revisions,
    complaints,
    model_predictions,
    processing_artifacts,
    processing_jobs,
    processing_stages,
    transcript_segments,
    transcripts,
)
from support_ai.support_views import complaint_query, get_transcripts, missing, one
from support_ai.workflow import ACTIVE, WORK_PENDING

router = APIRouter(prefix="/api/v1", tags=["original evidence"])


class RuntimeInfo(BaseModel):
    device: str | None = None
    precision: str | None = None
    inference_seconds: float | None = None


class ArtifactInfo(BaseModel):
    artifact_id: UUID
    contract_version: str
    synthetic: bool
    model: str | None = None
    model_version: str | None = None
    model_revision: str | None = None
    execution_ms: int | None = None
    runtime: RuntimeInfo | None = None


class TranscriptSegmentView(BaseModel):
    id: UUID
    ordinal: int
    start_ms: int
    end_ms: int
    original_text: str
    time_source: Literal["whisper_timestamp", "window_bound"] | None = None


class LegacyTranscriptSegment(BaseModel):
    id: UUID
    transcript_id: UUID
    ordinal: int
    start_ms: int
    end_ms: int
    original_text: str
    speaker: str | None
    speaker_role: str | None
    confidence: float | None


class LegacyTranscript(BaseModel):
    id: UUID
    job_id: UUID
    artifact_id: UUID
    original_text: str
    normalized_text: str
    language: str
    duration_ms: int
    synthetic: bool
    created_at: datetime
    segments: list[LegacyTranscriptSegment]


class SelectedTranscript(BaseModel):
    id: UUID
    job_id: UUID
    original_text: str
    duration_ms: int
    synthetic: bool
    segments: list[TranscriptSegmentView]
    artifact: ArtifactInfo


class TranscriptHeader(BaseModel):
    id: UUID
    job_id: UUID
    duration_ms: int
    synthetic: bool
    artifact: ArtifactInfo


class TranscriptPage(Page[TranscriptSegmentView]):
    transcript: TranscriptHeader | None


class ClassificationView(BaseModel):
    id: UUID
    outcome: str
    kind: str
    requires_review: bool
    primary: str | None = None
    scores: list[tuple[str, float]]
    artifact: ArtifactInfo


class AlignmentView(BaseModel):
    extraction_id: UUID
    source: Literal["fixture", "rerun", "reused", "unavailable"]
    primary: str | None
    supporting: list[str]
    score: float | None
    scores: list[tuple[str, float]] = Field(default_factory=list)
    reason: str | None
    valid_evidence: bool
    runtime: RuntimeInfo | None = None


class CallSummaryView(BaseModel):
    highlights: list[str]
    prompt_version: str | None
    artifact: ArtifactInfo


class RunPredictions(BaseModel):
    job_id: UUID
    transcript_id: UUID | None
    policy_id: UUID
    synthetic: bool
    classification: ClassificationView | None = None
    summary_status: Literal[
        "pending", "available", "no_speech", "withheld", "failed", "unavailable"
    ] = "unavailable"
    summary: CallSummaryView | None = None
    alignment_id: UUID | None = None
    alignment: list[AlignmentView] = Field(default_factory=list)
    route_reason: str | None = None


class Excerpt(BaseModel):
    segment_id: UUID
    start_offset: int | None
    end_offset: int | None
    start_ms: int
    end_ms: int
    text: str


class RevisionView(BaseModel):
    id: UUID
    transcript_id: UUID
    revision: int
    title: str
    requested_action: str | None
    summary: str | None
    resolution: str
    approved: bool
    created_at: datetime
    actor_id: UUID | None = None
    evidence: list[Excerpt]


def artifact_columns() -> tuple[Any, ...]:
    fields = processing_artifacts.c
    return (
        fields.id.label("artifact_id"),
        fields.synthetic,
        fields.contract_version,
        fields.provenance,
    )


def artifact_info(row: Any, runtime: Any) -> ArtifactInfo:
    provenance = row["provenance"]
    provider = provenance.get("provider") or {}
    return ArtifactInfo(
        artifact_id=row["artifact_id"],
        synthetic=row["synthetic"],
        contract_version=row["contract_version"],
        model=provider.get("model"),
        model_version=provider.get("model_version"),
        model_revision=provider.get("model_revision"),
        execution_ms=provenance.get("execution_ms"),
        runtime=RuntimeInfo.model_validate(runtime) if runtime else None,
    )


async def _run(session: AsyncSession, call_id: UUID, job_id: UUID) -> Any:
    return await one(
        session,
        select(
            processing_jobs.c.id,
            processing_jobs.c.policy_id,
            processing_jobs.c.pipeline_version,
            processing_jobs.c.state,
        ).where(processing_jobs.c.call_id == call_id, processing_jobs.c.id == job_id),
    )


async def _call_summary(session: AsyncSession, output: RunPredictions, job_state: str) -> None:
    stage = processing_stages.c
    artifact = processing_artifacts.c
    row = (
        (
            await session.execute(
                select(stage.state, stage.error_code, artifact.body, *artifact_columns())
                .select_from(
                    processing_stages.outerjoin(
                        processing_artifacts,
                        and_(artifact.stage_id == stage.id, artifact.kind == "summarize"),
                    )
                )
                .where(stage.job_id == output.job_id, stage.name == "summarize")
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        return
    body = row["body"] or {}
    highlights = body.get("highlights")
    if (
        row["state"] == "SUCCEEDED"
        and output.transcript_id is not None
        and body.get("transcript_id") == str(output.transcript_id)
        and highlights
    ):
        provider = row["provenance"].get("provider") or {}
        output.summary = CallSummaryView(
            highlights=[item["text"] for item in highlights],
            prompt_version=provider.get("prompt_version"),
            artifact=artifact_info(row, None),
        )
        output.summary_status = "available"
    elif row["error_code"] == "no_speech":
        output.summary_status = "no_speech"
    elif row["error_code"] == "gapgpt_export_not_approved":
        output.summary_status = "withheld"
    elif row["state"] == "FAILED" or row["error_code"] in (
        "summary_incomplete",
        "failed_dependency",
    ):
        output.summary_status = "failed"
    elif row["state"] in ("PENDING", *WORK_PENDING) and job_state in ACTIVE:
        output.summary_status = "pending"


async def selected_transcript(
    session: AsyncSession, call_id: UUID, job_id: UUID
) -> list[SelectedTranscript]:
    await _run(session, call_id, job_id)
    row = (
        (
            await session.execute(
                select(
                    transcripts.c.id,
                    transcripts.c.job_id,
                    transcripts.c.original_text,
                    transcripts.c.duration_ms,
                    *artifact_columns(),
                )
                .join(processing_artifacts, processing_artifacts.c.id == transcripts.c.artifact_id)
                .where(transcripts.c.job_id == job_id)
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        return []
    runtime = row["provenance"].get("runtime", {})
    timing = runtime.get("timestamp_sources", [])
    segments = (
        await session.execute(
            select(transcript_segments)
            .where(transcript_segments.c.transcript_id == row["id"])
            .order_by(transcript_segments.c.ordinal)
        )
    ).mappings()
    output = []
    for segment in segments:
        ordinal = segment["ordinal"]
        source = timing[ordinal] if ordinal < len(timing) else None
        output.append(
            TranscriptSegmentView.model_validate(
                {
                    **segment,
                    "time_source": source
                    if source in ("whisper_timestamp", "window_bound")
                    else None,
                }
            )
        )
    return [
        SelectedTranscript.model_validate(
            {
                **row,
                "segments": output,
                "artifact": artifact_info(row, runtime),
            }
        )
    ]


def _alignments(row: Any, synthetic: bool) -> list[AlignmentView]:
    reruns = {
        record["candidate"]: record
        for record in row.body.get("runtime", {}).get("per_complaint", [])
    }
    result = []
    for proposal in row.body.get("proposals", []):
        extraction = proposal["candidate"]["extraction_id"]
        native = reruns.get(extraction, {}).get("native")
        mapped = reruns.get(extraction, {}).get("mapped") or {}
        source: Literal["fixture", "rerun", "reused", "unavailable"]
        if native is not None:
            source = "rerun"
        elif not proposal.get("valid_evidence") or proposal.get("primary") is None:
            source = "unavailable"
        else:
            source = "fixture" if synthetic else "reused"
        result.append(
            AlignmentView(
                extraction_id=UUID(extraction),
                source=source,
                primary=proposal.get("primary"),
                supporting=proposal.get("supporting", []),
                score=proposal.get("score"),
                scores=mapped.get("scores", []),
                reason=proposal.get("review_reason"),
                valid_evidence=proposal.get("valid_evidence", False),
                runtime=RuntimeInfo.model_validate(native) if native else None,
            )
        )
    return result


@router.get("/calls/{call_id}/predictions")
async def call_predictions(
    request: Request, principal: CurrentPrincipal, call_id: UUID, job_id: UUID
) -> RunPredictions:
    if not principal.full_recordings:
        raise missing()
    async with request.app.state.database() as session:
        run = await _run(session, call_id, job_id)
        transcript_id = await session.scalar(
            select(transcripts.c.id).where(transcripts.c.job_id == job_id)
        )
        output = RunPredictions(
            job_id=job_id,
            transcript_id=transcript_id,
            policy_id=run["policy_id"],
            synthetic=run["pipeline_version"] != "real-v1",
        )
        await _call_summary(session, output, run["state"])
        if transcript_id is None:
            return output
        prediction = (
            (
                await session.execute(
                    select(model_predictions.c.id, model_predictions.c.result, *artifact_columns())
                    .join(
                        processing_artifacts,
                        processing_artifacts.c.id == model_predictions.c.artifact_id,
                    )
                    .where(
                        model_predictions.c.job_id == job_id,
                        model_predictions.c.transcript_id == transcript_id,
                    )
                    .order_by(model_predictions.c.created_at.desc(), model_predictions.c.id.desc())
                    .limit(1)
                )
            )
            .mappings()
            .one_or_none()
        )
        if prediction:
            runtime = prediction["provenance"].get("runtime", {})
            output.classification = ClassificationView.model_validate(
                {
                    **prediction["result"],
                    "id": prediction["id"],
                    "primary": runtime.get("primary"),
                    "artifact": artifact_info(prediction, runtime.get("native")),
                }
            )
        artifacts = {
            row.kind: row
            for row in await session.execute(
                select(
                    processing_artifacts.c.id,
                    processing_artifacts.c.kind,
                    processing_artifacts.c.body,
                )
                .join(processing_stages, processing_stages.c.id == processing_artifacts.c.stage_id)
                .where(
                    processing_stages.c.job_id == job_id,
                    processing_stages.c.name == "route",
                    processing_artifacts.c.kind.in_(("alignment", "validation")),
                )
            )
        }
        if validation := artifacts.get("validation"):
            if validation.body.get("transcript_id") == str(transcript_id):
                output.route_reason = validation.body.get("review_reason")
                if alignment := artifacts.get("alignment"):
                    output.alignment_id = alignment.id
                    output.alignment = _alignments(alignment, output.synthetic)
        return output


def excerpt_query() -> Select[Any]:
    evidence = complaint_evidence.c
    segment = transcript_segments.c
    return (
        select(
            evidence.revision_id,
            evidence.segment_id,
            evidence.start_offset,
            evidence.end_offset,
            segment.start_ms,
            segment.end_ms,
            segment.original_text,
        )
        .join(transcript_segments, segment.id == evidence.segment_id)
        .order_by(segment.ordinal, evidence.start_offset)
    )


def excerpt(row: Any) -> Excerpt:
    return Excerpt.model_validate(
        {
            **row,
            "text": row["original_text"][row["start_offset"] : row["end_offset"]],
        }
    )


@router.get("/complaints/{complaint_id}/revisions")
async def complaint_revisions_view(
    request: Request, principal: CurrentPrincipal, complaint_id: UUID
) -> list[RevisionView]:
    manager = not principal.roles.isdisjoint(MANAGERS)
    async with request.app.state.database() as session:
        complaint = await one(
            session, complaint_query(principal).where(complaints.c.id == complaint_id)
        )
        revision = complaint_revisions.c
        query = select(complaint_revisions).where(revision.complaint_id == complaint_id)
        if not manager:
            query = query.where(revision.id == complaint["revision_id"])
        rows = (await session.execute(query.order_by(revision.revision))).mappings().all()
        return await revision_items(session, rows, manager)


async def revision_items(session: AsyncSession, rows: Any, manager: bool) -> list[RevisionView]:
    excerpts: dict[UUID, list[Excerpt]] = {row["id"]: [] for row in rows}
    if excerpts:
        for item in (
            await session.execute(
                excerpt_query().where(complaint_evidence.c.revision_id.in_(excerpts))
            )
        ).mappings():
            excerpts[item["revision_id"]].append(excerpt(item))
    return [
        RevisionView.model_validate(
            {
                **row,
                "evidence": excerpts[row["id"]],
                "actor_id": row["actor_id"] if manager else None,
            }
        )
        for row in rows
    ]


@router.get("/complaints/{complaint_id}/revisions/page", responses=PAGE_ERRORS)
async def page_complaint_revisions(
    request: Request,
    principal: CurrentPrincipal,
    complaint_id: UUID,
    sort: Literal["oldest", "newest"] = "oldest",
    cursor: PageCursor | None = None,
    limit: PageSize = 25,
) -> Page[RevisionView]:
    async with history_snapshot(request, principal) as (session, current):
        complaint = await one(
            session, complaint_query(current).where(complaints.c.id == complaint_id)
        )
        manager = current.full_recordings
        revision = complaint_revisions.c
        context = history_context("complaint-revisions", current, complaint_id, sort)
        query = select(complaint_revisions).where(revision.complaint_id == complaint_id)
        if not manager:
            query = query.where(revision.id == complaint["revision_id"])
        if cursor is not None:
            position = decode_ordinal(context, cursor)
            if not manager:
                raise ApiError(422, "invalid_cursor", "Cursor does not match this listing.")
            query = query.where(
                revision.revision < position if sort == "newest" else revision.revision > position
            )
        order = revision.revision.desc() if sort == "newest" else revision.revision.asc()
        rows = (await session.execute(query.order_by(order).limit(limit + 1))).mappings().all()
        items = await revision_items(session, rows[:limit], manager)
        return Page(
            items=items,
            next_cursor=ordinal_cursor(context, items[-1].revision) if len(rows) > limit else None,
        )


async def audit_transcript(
    session: AsyncSession, principal: CurrentPrincipal, call_id: UUID, correlation: str
) -> None:
    await session.execute(
        insert(audit_logs).values(
            actor_id=principal.id,
            action="transcript.read",
            resource_type="call",
            resource_id=call_id,
            correlation_id=correlation,
        )
    )


@router.get("/calls/{call_id}/transcripts")
async def transcripts_view(
    request: Request,
    principal: CurrentPrincipal,
    call_id: UUID,
    job_id: UUID | None = None,
) -> list[SelectedTranscript] | list[LegacyTranscript]:
    if job_id is None:
        return [
            LegacyTranscript.model_validate(row)
            for row in await get_transcripts(request, principal, call_id)
        ]
    if not principal.full_recordings:
        raise missing()
    async with request.app.state.database.begin() as session:
        result = await selected_transcript(session, call_id, job_id)
        await audit_transcript(session, principal, call_id, request.state.request_id)
        return result


@router.get("/calls/{call_id}/transcripts/segments", responses=PAGE_ERRORS)
async def page_transcript_segments(
    request: Request,
    principal: CurrentPrincipal,
    call_id: UUID,
    job_id: UUID,
    start_segment_id: UUID | None = None,
    cursor: PageCursor | None = None,
    limit: PageSize = 25,
) -> TranscriptPage:
    async with history_snapshot(request, principal) as (session, current):
        if not current.full_recordings:
            raise missing()
        await _run(session, call_id, job_id)
        artifact = processing_artifacts.c
        runtime = artifact.provenance["runtime"]
        transcript = transcripts.c
        row = (
            (
                await session.execute(
                    select(
                        transcript.id,
                        transcript.job_id,
                        transcript.duration_ms,
                        artifact.id.label("artifact_id"),
                        artifact.synthetic,
                        artifact.contract_version,
                        artifact.provenance.op("-")("runtime").label("provenance"),
                        runtime.op("-")("timestamp_sources").label("runtime"),
                    )
                    .join(processing_artifacts, artifact.id == transcript.artifact_id)
                    .join(processing_stages, processing_stages.c.id == artifact.stage_id)
                    .where(transcript.job_id == job_id, processing_stages.c.job_id == job_id)
                )
            )
            .mappings()
            .one_or_none()
        )
        context = history_context("transcript-segments", current, call_id, job_id, start_segment_id)
        position = decode_ordinal(context, cursor) if cursor is not None else None
        await audit_transcript(session, current, call_id, request.state.request_id)
        if row is None:
            if start_segment_id is not None:
                raise missing()
            return TranscriptPage(items=[], next_cursor=None, transcript=None)
        segment = transcript_segments.c
        query = (
            select(
                segment.id,
                segment.ordinal,
                segment.start_ms,
                segment.end_ms,
                segment.original_text,
                runtime["timestamp_sources"][type_coerce(segment.ordinal, Integer())].astext.label(
                    "time_source"
                ),
            )
            .select_from(transcript_segments)
            .join(transcripts, transcript.id == segment.transcript_id)
            .join(processing_artifacts, artifact.id == transcript.artifact_id)
            .where(segment.transcript_id == row["id"])
        )
        if start_segment_id is not None:
            start = await session.scalar(
                select(segment.ordinal).where(
                    segment.transcript_id == row["id"], segment.id == start_segment_id
                )
            )
            if start is None:
                raise missing()
            query = query.where(segment.ordinal >= start)
        if position is not None:
            query = query.where(segment.ordinal > position)
        rows = (
            (await session.execute(query.order_by(segment.ordinal).limit(limit + 1)))
            .mappings()
            .all()
        )
        items = [
            TranscriptSegmentView.model_validate(
                {
                    **item,
                    "time_source": item["time_source"]
                    if item["time_source"] in ("whisper_timestamp", "window_bound")
                    else None,
                }
            )
            for item in rows[:limit]
        ]
        return TranscriptPage(
            items=items,
            next_cursor=ordinal_cursor(context, items[-1].ordinal) if len(rows) > limit else None,
            transcript=TranscriptHeader.model_validate(
                {**row, "artifact": artifact_info(row, row["runtime"])}
            ),
        )
