"""Bounded API command inputs and sanitized audit access."""

from uuid import UUID

from fastapi import APIRouter, Request
from sqlalchemy import select
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from support_ai.auth import CurrentPrincipal
from support_ai.catalog import MANAGERS, Entity, Page, PageSize, _page
from support_ai.errors import ApiError
from support_ai.persistence.schema_v1 import audit_logs

router = APIRouter(prefix="/api/v1", tags=["audit"])


class AuditEvent(Entity):
    actor_id: UUID | None
    action: str
    resource_type: str
    resource_id: UUID | None
    correlation_id: str | None


@router.get("/audit-logs")
async def audit_trail(
    request: Request,
    principal: CurrentPrincipal,
    action: str | None = None,
    resource_id: UUID | None = None,
    resource_type: str | None = None,
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[AuditEvent]:
    principal.require(*MANAGERS, "auditor")
    fields = audit_logs.c
    query = select(
        fields.id,
        fields.actor_id,
        fields.action,
        fields.resource_type,
        fields.resource_id,
        fields.correlation_id,
        fields.created_at,
    )
    for column, value in (
        (fields.action, action),
        (fields.resource_id, resource_id),
        (fields.resource_type, resource_type),
    ):
        if value is not None:
            query = query.where(column == value)
    async with request.app.state.database() as session:
        return await _page(
            session,
            query,
            fields,
            AuditEvent,
            context=f"audit:{principal.id}:{action}:{resource_id}:{resource_type}",
            cursor=cursor,
            limit=limit,
        )


class CommandBodyLimit:
    """Read bounded command bodies before their schema decoder."""

    def __init__(self, app: ASGIApp, limit: int = 64 * 1024) -> None:
        self.app = app
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] not in ("POST", "PUT", "PATCH", "DELETE")
            or (scope["method"] == "POST" and scope["path"] == "/api/v1/calls")
        ):
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        length = request.headers.get("content-length", "")
        if (
            length.isascii()
            and length.isdecimal()
            and (len(length) > 10 or int(length) > self.limit)
        ):
            await self._reject(request, scope, receive, send)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.limit:
                await self._reject(request, scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break
        raw = bytes(body)
        sent_body = False

        async def replay() -> Message:
            nonlocal sent_body
            if sent_body:
                return await receive()
            sent_body = True
            return {"type": "http.request", "body": raw, "more_body": False}

        await self.app(scope, replay, send)

    async def _reject(self, request: Request, scope: Scope, receive: Receive, send: Send) -> None:
        error = ApiError(413, "payload_too_large", "Request body exceeds the limit.")
        await error.response(request)(scope, receive, send)
