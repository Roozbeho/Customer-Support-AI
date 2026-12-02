"""Keycloak token verification and current PostgreSQL application identity."""

import asyncio
import json
import re
from dataclasses import dataclass, field
from time import monotonic
from typing import Annotated
from uuid import UUID

import httpx
import jwt
from fastapi import Depends, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from support_ai.errors import ApiError
from support_ai.persistence.schema_v1 import source_grants, user_departments, user_roles, users
from support_ai.settings import Settings

ROLES = frozenset(
    {
        "super_admin",
        "support_manager",
        "department_manager",
        "department_employee",
        "ai_reviewer",
        "auditor",
        "ml_engineer",
        "integration_service",
    }
)
_KEY_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
_CHALLENGE = {"WWW-Authenticate": "Bearer"}


def unauthorized() -> ApiError:
    return ApiError(401, "invalid_token", "A valid access token is required.", headers=_CHALLENGE)


def forbidden() -> ApiError:
    return ApiError(403, "forbidden", "Access denied.")


@dataclass(frozen=True, slots=True)
class TokenIdentity:
    issuer: str
    subject: str
    client_id: str
    expires_at: int | None = field(default=None, compare=False, repr=False)
    session_id: str | None = field(default=None, compare=False, repr=False)


@dataclass(frozen=True, slots=True)
class Principal:
    id: UUID
    identity: TokenIdentity
    roles: frozenset[str]
    departments: frozenset[UUID]
    sources: frozenset[UUID]

    def require(self, *roles: str) -> None:
        if self.roles.isdisjoint(roles):
            raise forbidden()

    @property
    def full_recordings(self) -> bool:
        return bool(self.roles & {"super_admin", "support_manager"})


class OIDCVerifier:
    def __init__(self, settings: Settings, http: httpx.AsyncClient) -> None:
        self.settings = settings
        self.http = http
        self._keys: dict[str, jwt.PyJWK] = {}
        self._expires = 0.0
        self._stale_until = 0.0
        self._refresh_after = 0.0
        self._lock = asyncio.Lock()

    async def verify(self, token: str) -> TokenIdentity:
        if not 1 <= len(token) <= 8192:
            raise unauthorized()
        try:
            header = jwt.get_unverified_header(token)
            kid = header.get("kid")
            if (
                header.get("alg") != "RS256"
                or not isinstance(kid, str)
                or not _KEY_ID.fullmatch(kid)
                or (set(header) & {"jku", "x5u", "jwk", "crit"})
            ):
                raise unauthorized()
            key = await self._key(kid)
            claims = jwt.decode(
                token,
                key=key,
                algorithms=["RS256"],
                issuer=self.settings.oidc_issuer,
                audience=self.settings.oidc_audience,
                leeway=5,
                options={"require": ["iss", "aud", "sub", "iat", "exp", "typ", "azp"]},
            )
            subject = claims["sub"]
            client_id = claims["azp"]
            if (
                claims["typ"] != "Bearer"
                or not isinstance(subject, str)
                or not 1 <= len(subject) <= 255
                or not isinstance(client_id, str)
                or client_id not in self.settings.oidc_allowed_clients
                or type(claims["iat"]) is not int
                or type(claims["exp"]) is not int
                or not 0 < claims["exp"] - claims["iat"] <= 300
            ):
                raise unauthorized()
        except (jwt.PyJWTError, OverflowError, TypeError, ValueError):
            raise unauthorized() from None
        sid = claims.get("sid")
        return TokenIdentity(
            self.settings.oidc_issuer,
            subject,
            client_id,
            claims["exp"],
            sid if isinstance(sid, str) and 1 <= len(sid) <= 255 else None,
        )

    async def _key(self, kid: str) -> jwt.PyJWK:
        if kid in self._keys and monotonic() < self._expires:
            return self._keys[kid]
        async with self._lock:
            now = monotonic()
            if (kid not in self._keys or now >= self._expires) and now >= self._refresh_after:
                self._refresh_after = now + 5
                try:
                    await self._refresh()
                except (httpx.HTTPError, jwt.PyJWTError, ValueError, TypeError):
                    if not self._keys or now >= self._stale_until:
                        raise ApiError(
                            503,
                            "identity_unavailable",
                            "Identity verification is temporarily unavailable.",
                        ) from None
            if kid in self._keys and monotonic() < self._stale_until:
                return self._keys[kid]
        raise unauthorized()

    async def _refresh(self) -> None:
        document = bytearray()
        async with self.http.stream("GET", self.settings.oidc_jwks_url) as response:
            response.raise_for_status()
            async for content in response.aiter_bytes():
                document.extend(content)
                if len(document) > 65536:
                    raise ValueError("JWKS response is too large")
        body = json.loads(document)
        if not isinstance(body, dict) or not isinstance(body.get("keys"), list):
            raise ValueError("Invalid JWKS document")
        keys: dict[str, jwt.PyJWK] = {}
        for entry in body["keys"]:
            if not isinstance(entry, dict):
                raise ValueError("Invalid JWKS entry")
            kid = entry.get("kid")
            if (
                isinstance(kid, str)
                and _KEY_ID.fullmatch(kid)
                and entry.get("kty") == "RSA"
                and entry.get("use", "sig") == "sig"
                and entry.get("alg", "RS256") == "RS256"
            ):
                if kid in keys:
                    raise ValueError("Duplicate JWKS key ID")
                jwk = jwt.PyJWK.from_dict(entry, algorithm="RS256")
                if jwk.key.key_size < 2048:
                    raise ValueError("Unsupported signing key size")
                keys[kid] = jwk
        if not keys:
            raise ValueError("JWKS contains no supported signing key")
        self._keys = keys
        self._expires = monotonic() + 60
        self._stale_until = self._expires + 120


async def load_principal(session: AsyncSession, identity: TokenIdentity) -> Principal:
    user = (
        await session.execute(
            select(users.c.id, users.c.client_id).where(
                users.c.issuer == identity.issuer,
                users.c.subject == identity.subject,
                users.c.active.is_(True),
            )
        )
    ).one_or_none()
    if user is None or user.client_id not in (None, identity.client_id):
        raise forbidden()
    roles = await session.scalars(
        select(user_roles.c.role_code).where(user_roles.c.user_id == user.id)
    )
    departments = await session.scalars(
        select(user_departments.c.department_id).where(user_departments.c.user_id == user.id)
    )
    sources = await session.scalars(
        select(source_grants.c.source_id).where(source_grants.c.user_id == user.id)
    )
    return Principal(
        user.id, identity, frozenset(roles), frozenset(departments), frozenset(sources)
    )


BearerCredentials = Annotated[
    HTTPAuthorizationCredentials | None, Security(HTTPBearer(auto_error=False))
]


async def active_principal(request: Request, credentials: BearerCredentials) -> Principal:
    if credentials is None:
        raise unauthorized()
    identity = await request.app.state.oidc.verify(credentials.credentials)
    try:
        async with request.app.state.database() as session:
            return await load_principal(session, identity)
    except SQLAlchemyError:
        raise ApiError(
            503, "database_unavailable", "Authorization is temporarily unavailable."
        ) from None


CurrentPrincipal = Annotated[Principal, Depends(active_principal)]
