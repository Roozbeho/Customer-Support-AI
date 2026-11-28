"""Frozen initial Part 1 schema, shared by the initial Alembic revisions."""

from datetime import datetime
from uuid import UUID as UUIDValue

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    Numeric,
    Sequence,
    String,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData(
    naming_convention={
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "ux": "ux_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "ix": "ix_%(table_name)s_%(column_0_name)s",
    }
)

UUID = Uuid(as_uuid=True)
UTC_TIME = DateTime(timezone=True)
NOW = text("CURRENT_TIMESTAMP")
EMPTY_OBJECT = text("'{}'::jsonb")


def entity_id() -> Column[UUIDValue]:
    return Column("id", UUID, primary_key=True, server_default=text("gen_random_uuid()"))


def reference(name: str, target: str, *, optional: bool = False) -> Column[UUIDValue]:
    return Column(name, UUID, ForeignKey(target, ondelete="RESTRICT"), nullable=optional)


def created_at() -> Column[datetime]:
    return Column("created_at", UTC_TIME, nullable=False, server_default=NOW)


def version() -> Column[int]:
    return Column("version", Integer, nullable=False, server_default=text("1"))


def payload(name: str) -> Column[dict[str, object]]:
    return Column(name, JSONB, nullable=False, server_default=EMPTY_OBJECT)


users = Table(
    "users",
    metadata,
    entity_id(),
    Column("issuer", String(512), nullable=False),
    Column("subject", String(255), nullable=False),
    Column("client_id", String(128)),
    Column("display_name", String(240)),
    Column("active", Boolean, nullable=False, server_default=text("true")),
    version(),
    created_at(),
    UniqueConstraint("issuer", "subject"),
)
roles = Table("roles", metadata, Column("code", String(48), primary_key=True))
user_roles = Table(
    "user_roles",
    metadata,
    Column("user_id", UUID, ForeignKey("users.id"), primary_key=True),
    Column("role_code", String(48), ForeignKey("roles.code"), primary_key=True),
    created_at(),
)
departments = Table(
    "departments",
    metadata,
    entity_id(),
    Column("code", String(48), nullable=False, unique=True),
    Column("name", String(240), nullable=False),
    Column("description", Text, nullable=False),
    Column("responsibilities", Text, nullable=False),
    Column("routing_instructions", Text, nullable=False),
    Column("active", Boolean, nullable=False, server_default=text("true")),
    Column("updated_at", UTC_TIME, nullable=False, server_default=NOW),
    version(),
    created_at(),
    CheckConstraint("code ~ '^[a-z][a-z0-9_]{1,47}$'", name="code"),
    CheckConstraint(
        "code NOT IN ('other','no_complaint','insufficient_information','unknown')",
        name="department_code",
    ),
)
user_departments = Table(
    "user_departments",
    metadata,
    Column("user_id", UUID, ForeignKey("users.id"), primary_key=True),
    Column("department_id", UUID, ForeignKey("departments.id"), primary_key=True),
    created_at(),
    Index("ix_user_departments_department", "department_id"),
)
ingest_sources = Table(
    "ingest_sources",
    metadata,
    entity_id(),
    Column("code", String(64), nullable=False, unique=True),
    Column("active", Boolean, nullable=False, server_default=text("true")),
    created_at(),
)
source_grants = Table(
    "source_grants",
    metadata,
    Column("user_id", UUID, ForeignKey("users.id"), primary_key=True),
    Column("source_id", UUID, ForeignKey("ingest_sources.id"), primary_key=True),
    created_at(),
)
routing_policies = Table(
    "routing_policies",
    metadata,
    entity_id(),
    Column("revision", Integer, nullable=False, unique=True),
    Column("snapshot", JSONB, nullable=False),
    reference("created_by", "users.id", optional=True),
    created_at(),
    CheckConstraint("revision > 0 AND jsonb_typeof(snapshot) = 'object'", name="snapshot"),
)
policy_activation = Table(
    "policy_activation",
    metadata,
    Column("singleton", Boolean, primary_key=True, server_default=text("true")),
    reference("policy_id", "routing_policies.id"),
    Column("activated_at", UTC_TIME, nullable=False, server_default=NOW),
    reference("activated_by", "users.id", optional=True),
    CheckConstraint("singleton", name="single_active"),
)
customers = Table(
    "customers",
    metadata,
    entity_id(),
    reference("source_id", "ingest_sources.id"),
    Column("external_id", String(128)),
    Column("display_name", String(240), nullable=False),
    payload("metadata"),
    Column("archived_at", UTC_TIME),
    Column("updated_at", UTC_TIME, nullable=False, server_default=NOW),
    version(),
    created_at(),
    UniqueConstraint("source_id", "id"),
    UniqueConstraint("source_id", "external_id"),
    Index("ix_customers_source_cursor", "source_id", "created_at", "id"),
    CheckConstraint("length(btrim(display_name)) > 0", name="display_name"),
)
calls = Table(
    "calls",
    metadata,
    entity_id(),
    reference("source_id", "ingest_sources.id"),
    reference("owner_id", "users.id"),
    Column("customer_id", UUID),
    Column("external_call_id", String(128)),
    Column("recorded_at", UTC_TIME, nullable=False),
    Column("registered_at", UTC_TIME),
    Column("scenario", String(64)),
    created_at(),
    ForeignKeyConstraint(["source_id", "customer_id"], ["customers.source_id", "customers.id"]),
    Index(
        "ux_calls_source_external",
        "source_id",
        "external_call_id",
        unique=True,
        postgresql_where=text("external_call_id IS NOT NULL"),
    ),
    Index("ix_calls_source_cursor", "source_id", "created_at", "id"),
    Index("ix_calls_owner_cursor", "owner_id", "created_at", "id"),
)
upload_attempts = Table(
    "upload_attempts",
    metadata,
    entity_id(),
    reference("call_id", "calls.id"),
    Column("bucket", String(63), nullable=False),
    Column("object_key", String(512), nullable=False),
    Column("lease_token", UUID, nullable=False),
    Column("lease_expires_at", UTC_TIME, nullable=False),
    Column("state", String(20), nullable=False),
    Column("cleanup_after", UTC_TIME),
    created_at(),
    UniqueConstraint("bucket", "object_key"),
    UniqueConstraint("call_id", "id"),
    CheckConstraint("state IN ('RESERVED','FINALIZED','EXPIRED','DELETED')", name="state"),
    Index("ix_upload_attempts_expiry", "state", "lease_expires_at"),
    Index("ix_upload_attempts_cleanup", "state", "cleanup_after"),
)
audio_files = Table(
    "audio_files",
    metadata,
    entity_id(),
    reference("call_id", "calls.id"),
    Column("attempt_id", UUID, nullable=False),
    Column("original_name", String(240), nullable=False),
    Column("mime_type", String(80), nullable=False),
    Column("container", String(24), nullable=False),
    Column("codec", String(32), nullable=False),
    Column("byte_count", BigInteger, nullable=False),
    Column("duration_ms", Integer, nullable=False),
    Column("sample_rate", Integer, nullable=False),
    Column("channels", Integer, nullable=False),
    Column("sha256", String(64), nullable=False),
    Column("generation", Integer, nullable=False, server_default=text("1")),
    Column("availability", String(16), nullable=False, server_default=text("'AVAILABLE'")),
    created_at(),
    ForeignKeyConstraint(
        ["call_id", "attempt_id"], ["upload_attempts.call_id", "upload_attempts.id"]
    ),
    UniqueConstraint("call_id"),
    UniqueConstraint("call_id", "id"),
    CheckConstraint("byte_count > 0 AND duration_ms > 0", name="size_duration"),
    CheckConstraint("sample_rate BETWEEN 8000 AND 96000 AND channels IN (1,2)", name="format"),
    CheckConstraint("sha256 ~ '^[a-f0-9]{64}$' AND generation > 0", name="digest_generation"),
    CheckConstraint("availability IN ('AVAILABLE','MISSING','CORRUPT')", name="availability"),
)
audio_object_history = Table(
    "audio_object_history",
    metadata,
    entity_id(),
    reference("audio_id", "audio_files.id"),
    reference("attempt_id", "upload_attempts.id"),
    Column("generation", Integer, nullable=False),
    created_at(),
    UniqueConstraint("audio_id", "generation"),
    CheckConstraint("generation > 0", name="generation"),
)
capacity_slots = Table(
    "capacity_slots",
    metadata,
    Column("singleton", Boolean, primary_key=True, server_default=text("true")),
    CheckConstraint("singleton", name="singleton"),
)
idempotency_keys = Table(
    "idempotency_keys",
    metadata,
    entity_id(),
    reference("principal_id", "users.id"),
    Column("operation", String(96), nullable=False),
    Column("key", String(128), nullable=False),
    Column("fingerprint", String(64), nullable=False),
    Column("fingerprint_version", Integer, nullable=False),
    reference("call_id", "calls.id", optional=True),
    Column("result", JSONB),
    Column("expires_at", UTC_TIME),
    created_at(),
    UniqueConstraint("principal_id", "operation", "key"),
    CheckConstraint("fingerprint ~ '^[a-f0-9]{64}$'", name="fingerprint"),
    Index("ix_idempotency_keys_expiry", "expires_at"),
)
audit_logs = Table(
    "audit_logs",
    metadata,
    entity_id(),
    reference("actor_id", "users.id", optional=True),
    Column("action", String(96), nullable=False),
    Column("resource_type", String(48), nullable=False),
    Column("resource_id", UUID),
    Column("correlation_id", String(32)),
    payload("details"),
    created_at(),
    Index("ix_audit_logs_cursor", "created_at", "id"),
    Index("ix_audit_logs_resource", "resource_type", "resource_id"),
)

processing_jobs = Table(
    "processing_jobs",
    metadata,
    entity_id(),
    reference("call_id", "calls.id"),
    Column("audio_id", UUID, nullable=False),
    Column("parent_job_id", UUID),
    reference("policy_id", "routing_policies.id"),
    Column("run_number", Integer, nullable=False),
    Column("state", String(20), nullable=False),
    Column("pipeline_version", String(32), nullable=False),
    Column("provider_bindings", JSONB, nullable=False),
    Column("audio_sha256", String(64), nullable=False),
    Column("correlation_id", String(32), nullable=False),
    Column("error_code", String(64)),
    Column("started_at", UTC_TIME),
    Column("finished_at", UTC_TIME),
    version(),
    created_at(),
    UniqueConstraint("call_id", "run_number"),
    UniqueConstraint("call_id", "id"),
    ForeignKeyConstraint(["call_id", "audio_id"], ["audio_files.call_id", "audio_files.id"]),
    ForeignKeyConstraint(
        ["call_id", "parent_job_id"],
        ["processing_jobs.call_id", "processing_jobs.id"],
        name="fk_jobs_parent_same_call",
    ),
    CheckConstraint("run_number > 0 AND audio_sha256 ~ '^[a-f0-9]{64}$'", name="run_digest"),
    CheckConstraint(
        "state IN ('QUEUED','PROCESSING','NEEDS_REVIEW','COMPLETED','FAILED','CANCELLED')",
        name="state",
    ),
    Index(
        "ux_jobs_one_active_call",
        "call_id",
        unique=True,
        postgresql_where=text("state IN ('QUEUED','PROCESSING','NEEDS_REVIEW')"),
    ),
    Index("ix_jobs_state_cursor", "state", "created_at", "id"),
)
processing_stages = Table(
    "processing_stages",
    metadata,
    entity_id(),
    reference("job_id", "processing_jobs.id"),
    Column("name", String(32), nullable=False),
    Column("state", String(20), nullable=False),
    Column("generation", Integer, nullable=False, server_default=text("0")),
    Column("retry_epoch", Integer, nullable=False, server_default=text("0")),
    Column("attempt_count", Integer, nullable=False, server_default=text("0")),
    Column("due_at", UTC_TIME),
    Column("lease_token", UUID),
    Column("lease_expires_at", UTC_TIME),
    Column("error_code", String(64)),
    created_at(),
    UniqueConstraint("job_id", "name"),
    UniqueConstraint("job_id", "id"),
    CheckConstraint("generation >= 0 AND retry_epoch >= 0 AND attempt_count >= 0", name="attempts"),
    CheckConstraint(
        "state IN ('PENDING','QUEUED','RUNNING','SUCCEEDED','RETRY_PENDING',"
        "'FAILED','SKIPPED','CANCELLED')",
        name="state",
    ),
    CheckConstraint(
        "(state = 'RUNNING') = (lease_token IS NOT NULL AND lease_expires_at IS NOT NULL)",
        name="running_fence",
    ),
    Index("ix_stages_due", "state", "due_at"),
    Index("ix_stages_lease", "state", "lease_expires_at"),
)
stage_attempts = Table(
    "stage_attempts",
    metadata,
    entity_id(),
    reference("stage_id", "processing_stages.id"),
    Column("generation", Integer, nullable=False),
    Column("epoch", Integer, nullable=False),
    Column("attempt_number", Integer, nullable=False),
    Column("token", UUID, nullable=False, unique=True),
    Column("finished_at", UTC_TIME),
    Column("outcome", String(32)),
    Column("error_code", String(64)),
    created_at(),
    UniqueConstraint("stage_id", "epoch", "attempt_number"),
    CheckConstraint("generation > 0 AND epoch >= 0 AND attempt_number > 0", name="attempt"),
)
processing_artifacts = Table(
    "processing_artifacts",
    metadata,
    entity_id(),
    reference("stage_id", "processing_stages.id"),
    Column("kind", String(48), nullable=False),
    Column("contract_version", String(32), nullable=False),
    Column("body", JSONB, nullable=False),
    payload("provenance"),
    Column("synthetic", Boolean, nullable=False),
    created_at(),
    UniqueConstraint("stage_id", "kind"),
)
outbox_events = Table(
    "outbox_events",
    metadata,
    entity_id(),
    reference("stage_id", "processing_stages.id"),
    Column("generation", Integer, nullable=False),
    Column("queue", String(16), nullable=False),
    Column("envelope", JSONB, nullable=False),
    Column("available_at", UTC_TIME, nullable=False, server_default=NOW),
    Column("claim_token", UUID),
    Column("claim_until", UTC_TIME),
    Column("confirmed_at", UTC_TIME),
    Column("published_attempts", Integer, nullable=False, server_default=text("0")),
    created_at(),
    UniqueConstraint("stage_id", "generation"),
    CheckConstraint("queue IN ('audio','text','routing') AND generation > 0", name="dispatch"),
    CheckConstraint("(claim_token IS NULL) = (claim_until IS NULL)", name="claim"),
    Index("ix_outbox_due", "available_at", postgresql_where=text("confirmed_at IS NULL")),
    Index("ix_outbox_unclaimed", "confirmed_at", postgresql_where=text("confirmed_at IS NOT NULL")),
)
processed_events = Table(
    "processed_events",
    metadata,
    Column("event_id", UUID, ForeignKey("outbox_events.id"), primary_key=True),
    created_at(),
)
transcripts = Table(
    "transcripts",
    metadata,
    entity_id(),
    reference("job_id", "processing_jobs.id"),
    reference("artifact_id", "processing_artifacts.id"),
    Column("original_text", Text, nullable=False),
    Column("normalized_text", Text, nullable=False),
    Column("language", String(16), nullable=False),
    Column("duration_ms", Integer, nullable=False),
    Column("synthetic", Boolean, nullable=False),
    created_at(),
    UniqueConstraint("job_id"),
    UniqueConstraint("job_id", "id"),
    CheckConstraint("duration_ms > 0", name="duration"),
)
transcript_segments = Table(
    "transcript_segments",
    metadata,
    entity_id(),
    reference("transcript_id", "transcripts.id"),
    Column("ordinal", Integer, nullable=False),
    Column("start_ms", Integer, nullable=False),
    Column("end_ms", Integer, nullable=False),
    Column("speaker", String(64)),
    Column("speaker_role", String(24)),
    Column("original_text", Text, nullable=False),
    Column("confidence", Numeric(5, 4)),
    UniqueConstraint("transcript_id", "ordinal"),
    UniqueConstraint("transcript_id", "id"),
    CheckConstraint("ordinal >= 0 AND start_ms >= 0 AND end_ms > start_ms", name="coordinates"),
    CheckConstraint("confidence BETWEEN 0 AND 1", name="confidence"),
)
model_predictions = Table(
    "model_predictions",
    metadata,
    entity_id(),
    reference("job_id", "processing_jobs.id"),
    Column("transcript_id", UUID, nullable=False),
    reference("artifact_id", "processing_artifacts.id"),
    Column("extraction_id", UUID),
    Column("decision_type", String(24), nullable=False),
    Column("result", JSONB, nullable=False),
    created_at(),
    ForeignKeyConstraint(["job_id", "transcript_id"], ["transcripts.job_id", "transcripts.id"]),
    Index("ix_model_predictions_job", "job_id", "created_at"),
)

issues = Table(
    "issues",
    metadata,
    entity_id(),
    reference("call_id", "calls.id"),
    created_at(),
    UniqueConstraint("call_id", "id"),
)
complaints = Table(
    "complaints",
    metadata,
    entity_id(),
    Column("call_id", UUID, nullable=False),
    Column("job_id", UUID, nullable=False),
    Column("transcript_id", UUID, nullable=False),
    Column("extraction_id", UUID, nullable=False),
    Column("issue_id", UUID),
    created_at(),
    ForeignKeyConstraint(["call_id", "job_id"], ["processing_jobs.call_id", "processing_jobs.id"]),
    ForeignKeyConstraint(["call_id", "issue_id"], ["issues.call_id", "issues.id"]),
    ForeignKeyConstraint(["job_id", "transcript_id"], ["transcripts.job_id", "transcripts.id"]),
    UniqueConstraint("job_id", "extraction_id"),
    UniqueConstraint("id", "transcript_id"),
    Index("ix_complaints_issue", "issue_id"),
    Index("ix_complaints_call", "call_id", "created_at", "id"),
)
complaint_revisions = Table(
    "complaint_revisions",
    metadata,
    entity_id(),
    Column("complaint_id", UUID, nullable=False),
    Column("transcript_id", UUID, nullable=False),
    Column("revision", Integer, nullable=False),
    Column("title", Text, nullable=False),
    Column("requested_action", Text),
    Column("summary", Text),
    Column("resolution", String(24), nullable=False),
    Column("approved", Boolean, nullable=False, server_default=text("false")),
    reference("actor_id", "users.id", optional=True),
    payload("provenance"),
    created_at(),
    ForeignKeyConstraint(
        ["complaint_id", "transcript_id"], ["complaints.id", "complaints.transcript_id"]
    ),
    UniqueConstraint("complaint_id", "revision"),
    UniqueConstraint("id", "transcript_id"),
    CheckConstraint("revision > 0", name="revision"),
    CheckConstraint("resolution IN ('unresolved','resolved','unknown')", name="resolution"),
)
complaint_evidence = Table(
    "complaint_evidence",
    metadata,
    entity_id(),
    Column("revision_id", UUID, nullable=False),
    Column("transcript_id", UUID, nullable=False),
    Column("segment_id", UUID, nullable=False),
    Column("start_offset", Integer),
    Column("end_offset", Integer),
    created_at(),
    ForeignKeyConstraint(
        ["revision_id", "transcript_id"],
        ["complaint_revisions.id", "complaint_revisions.transcript_id"],
    ),
    ForeignKeyConstraint(
        ["transcript_id", "segment_id"],
        ["transcript_segments.transcript_id", "transcript_segments.id"],
    ),
    CheckConstraint(
        "(start_offset IS NULL AND end_offset IS NULL) OR "
        "(start_offset IS NOT NULL AND end_offset IS NOT NULL AND "
        "start_offset >= 0 AND end_offset > start_offset)",
        name="offsets",
    ),
    Index("ix_complaint_evidence_revision", "revision_id"),
)
department_assignments = Table(
    "department_assignments",
    metadata,
    entity_id(),
    reference("issue_id", "issues.id"),
    reference("department_id", "departments.id"),
    reference("complaint_id", "complaints.id"),
    Column("role", String(16), nullable=False),
    Column("confidence", Numeric(5, 4)),
    Column("ended_at", UTC_TIME),
    payload("provenance"),
    created_at(),
    CheckConstraint("role IN ('PRIMARY','SUPPORTING')", name="role"),
    CheckConstraint("confidence BETWEEN 0 AND 1", name="confidence"),
    Index(
        "ux_assignments_current_primary",
        "issue_id",
        unique=True,
        postgresql_where=text("ended_at IS NULL AND role = 'PRIMARY'"),
    ),
    Index(
        "ux_assignments_current_department",
        "issue_id",
        "department_id",
        unique=True,
        postgresql_where=text("ended_at IS NULL"),
    ),
    Index(
        "ix_assignments_department_scope",
        "department_id",
        "issue_id",
        postgresql_where=text("ended_at IS NULL"),
    ),
)
ticket_number = Sequence("ticket_number")
tickets = Table(
    "tickets",
    metadata,
    entity_id(),
    reference("issue_id", "issues.id"),
    Column("number", BigInteger, server_default=ticket_number.next_value(), nullable=False),
    reference("assignee_id", "users.id", optional=True),
    Column("priority", Integer, nullable=False),
    Column("state", String(24), nullable=False),
    Column("updated_at", UTC_TIME, nullable=False, server_default=NOW),
    version(),
    created_at(),
    UniqueConstraint("issue_id"),
    UniqueConstraint("number"),
    CheckConstraint("priority BETWEEN 1 AND 5", name="priority"),
    CheckConstraint(
        "state IN ('OPEN','ASSIGNED','IN_PROGRESS','WAITING_FOR_CUSTOMER',"
        "'RESOLVED','CLOSED','REJECTED')",
        name="state",
    ),
    Index("ix_tickets_cursor", "state", "created_at", "id"),
)
ticket_status_history = Table(
    "ticket_status_history",
    metadata,
    entity_id(),
    reference("ticket_id", "tickets.id"),
    reference("actor_id", "users.id", optional=True),
    Column("action", String(24), nullable=False),
    Column("previous_state", String(24)),
    Column("state", String(24), nullable=False),
    Column("reason", Text, nullable=False),
    payload("details"),
    created_at(),
    Index("ix_ticket_history_cursor", "ticket_id", "created_at", "id"),
)
human_reviews = Table(
    "human_reviews",
    metadata,
    entity_id(),
    reference("job_id", "processing_jobs.id"),
    reference("complaint_id", "complaints.id", optional=True),
    reference("reviewer_id", "users.id", optional=True),
    Column("reason_code", String(64), nullable=False),
    Column("state", String(16), nullable=False),
    payload("proposal"),
    version(),
    created_at(),
    CheckConstraint("state IN ('OPEN','APPROVED','CORRECTED','REJECTED')", name="state"),
    Index("ix_reviews_job", "job_id", "state"),
    Index("ix_reviews_scope_cursor", "reviewer_id", "state", "created_at", "id"),
)
review_actions = Table(
    "review_actions",
    metadata,
    entity_id(),
    reference("review_id", "human_reviews.id"),
    reference("actor_id", "users.id"),
    Column("action", String(24), nullable=False),
    Column("reason", Text, nullable=False),
    payload("details"),
    created_at(),
    Index("ix_review_actions_cursor", "review_id", "created_at", "id"),
)
notifications = Table(
    "notifications",
    metadata,
    entity_id(),
    reference("ticket_id", "tickets.id"),
    Column("kind", String(48), nullable=False),
    Column("state", String(16), nullable=False, server_default=text("'INTERNAL'")),
    Column("synthetic", Boolean, nullable=False, server_default=text("true")),
    payload("body"),
    created_at(),
    UniqueConstraint("ticket_id", "kind"),
    CheckConstraint("synthetic AND state = 'INTERNAL'", name="internal_synthetic"),
)

IDENTITY = (
    users,
    roles,
    user_roles,
    departments,
    user_departments,
    ingest_sources,
    source_grants,
    routing_policies,
    policy_activation,
    customers,
    audit_logs,
)
INGESTION = (
    calls,
    upload_attempts,
    audio_files,
    audio_object_history,
    capacity_slots,
    idempotency_keys,
)
WORKFLOW = (
    processing_jobs,
    processing_stages,
    stage_attempts,
    processing_artifacts,
    outbox_events,
    processed_events,
    transcripts,
    transcript_segments,
    model_predictions,
)
TICKETING = (
    issues,
    complaints,
    complaint_revisions,
    complaint_evidence,
    department_assignments,
    tickets,
    ticket_status_history,
    human_reviews,
    review_actions,
    notifications,
)
SCHEMA_HEAD = "0004_ticketing"
