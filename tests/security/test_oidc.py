from datetime import UTC, datetime, timedelta

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

from support_ai.auth import OIDCVerifier
from support_ai.errors import ApiError
from support_ai.settings import Settings

pytestmark = [pytest.mark.security, pytest.mark.m04, pytest.mark.asyncio]


@pytest.fixture(scope="module")
def signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def oidc(signing_key):
    settings = Settings(_env_file=None)
    public_key = RSAAlgorithm.to_jwk(signing_key.public_key(), as_dict=True)
    public_key.update(kid="signed", alg="RS256", use="sig")
    calls = []

    def keys(request):
        calls.append(str(request.url))
        return httpx.Response(200, json={"keys": [public_key]})

    http = httpx.AsyncClient(transport=httpx.MockTransport(keys), trust_env=False)
    return settings, OIDCVerifier(settings, http), http, calls


def token(settings, signing_key, **overrides):
    now = datetime.now(UTC)
    claims = {
        "iss": settings.oidc_issuer,
        "aud": settings.oidc_audience,
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "sub": "synthetic-subject",
        "typ": "Bearer",
        "azp": "support-ingest",
        **overrides,
    }
    return jwt.encode(claims, signing_key, algorithm="RS256", headers={"kid": "signed"})


async def test_verified_claims_and_fixed_url_cache(oidc, signing_key):
    settings, verifier, http, calls = oidc
    async with http:
        encoded = token(settings, signing_key)
        for _ in range(2):
            claims = await verifier.verify(encoded)
            assert claims.subject == "synthetic-subject"
            assert claims.client_id == "support-ingest"
    assert calls == [settings.oidc_jwks_url]


@pytest.mark.parametrize(
    "changes",
    [
        {"aud": "another-api"},
        {"iss": "https://rogue.invalid"},
        {"azp": "untrusted-client"},
        {"typ": "ID"},
        {"exp": datetime.now(UTC) - timedelta(seconds=60)},
        {"iat": datetime.now(UTC) + timedelta(seconds=60)},
        {"sub": ""},
    ],
)
async def test_rejects_invalid_claims(oidc, signing_key, changes):
    settings, verifier, http, _ = oidc
    async with http:
        with pytest.raises(ApiError) as caught:
            await verifier.verify(token(settings, signing_key, **changes))
    assert caught.value.status == 401
    assert "synthetic-subject" not in str(caught.value)


async def test_invalid_key_and_header(oidc, signing_key):
    settings, verifier, http, calls = oidc
    payload = jwt.decode(token(settings, signing_key), options={"verify_signature": False})
    async with http:
        with pytest.raises(ApiError):
            await verifier.verify(jwt.encode(payload, "s" * 32, algorithm="HS256"))
        with pytest.raises(ApiError):
            await verifier.verify(
                jwt.encode(payload, signing_key, algorithm="RS256", headers={"kid": "unexpected"})
            )
    assert calls == [settings.oidc_jwks_url]


async def test_key_rotation_refreshes_within_cooldown(signing_key, monkeypatch):
    import support_ai.auth as auth

    settings = Settings(_env_file=None)
    second = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = [1000.0]
    monkeypatch.setattr(auth, "monotonic", lambda: now[0])
    public = RSAAlgorithm.to_jwk(signing_key.public_key(), as_dict=True)
    public.update(kid="signed", alg="RS256")
    replacement = RSAAlgorithm.to_jwk(second.public_key(), as_dict=True)
    replacement.update(kid="rotated", alg="RS256")
    document = {"keys": [public]}
    requests = []

    def serve(request):
        requests.append(request.url)
        return httpx.Response(200, json=document)

    async with httpx.AsyncClient(transport=httpx.MockTransport(serve)) as http:
        verifier = OIDCVerifier(settings, http)
        original = token(settings, signing_key)
        assert (await verifier.verify(original)).subject
        claims = jwt.decode(original, options={"verify_signature": False})
        rotated = jwt.encode(claims, second, algorithm="RS256", headers={"kid": "rotated"})
        document["keys"] = [replacement]
        with pytest.raises(ApiError):
            await verifier.verify(rotated)
        now[0] += 6
        assert (await verifier.verify(rotated)).subject
        with pytest.raises(ApiError):
            await verifier.verify(original)
    assert len(requests) == 2
