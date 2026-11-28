import os

import httpx
import pytest

pytestmark = [pytest.mark.m04, pytest.mark.integration]


def test_live_service_token_and_current_local_scope(infra):
    project, endpoint, compose = infra
    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        result = client.post(
            f"/realms/{project}/protocol/openid-connect/token",
            data={
                "grant_type": "client_credentials",
                "client_id": "support-ingest",
                "client_secret": os.environ["SUPPORT_INGEST_SECRET"],
            },
        )
        assert result.status_code == 200
        token = result.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        assert client.get("/api/v1/users/me").status_code == 401
        assert client.get("/api/v1/users/me", headers=headers).status_code == 403
        probe = """
import os
import jwt
from sqlalchemy import text
from support_ai.persistence.database import sync_engine
from support_ai.settings import Settings
claim = jwt.decode(os.environ["SYNTHETIC_TEST_TOKEN"], options={"verify_signature": False})
engine = sync_engine(Settings())
with engine.begin() as db:
    db.execute(text("INSERT INTO users (issuer, subject, client_id) "
                    "VALUES (:issuer, :subject, :client) ON CONFLICT (issuer, subject) "
                    "DO UPDATE SET active=true"),
               {"issuer": claim["iss"], "subject": claim["sub"], "client": claim["azp"]})
    db.execute(text("INSERT INTO user_roles (user_id, role_code) "
                    "SELECT id, 'integration_service' FROM users WHERE issuer=:issuer "
                    "AND subject=:subject ON CONFLICT DO NOTHING"),
               {"issuer": claim["iss"], "subject": claim["sub"]})
"""
        compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "-e",
            "SYNTHETIC_TEST_TOKEN",
            "api",
            "python",
            "-",
            source=probe,
            variables={"SYNTHETIC_TEST_TOKEN": token},
        )
        assert client.get("/api/v1/users/me", headers=headers).json()["roles"] == [
            "integration_service"
        ]
        assert client.get("/api/v1/users", headers=headers).status_code == 403
        change = """
import os
import jwt
from sqlalchemy import text
from support_ai.persistence.database import sync_engine
from support_ai.settings import Settings
claim = jwt.decode(os.environ["SYNTHETIC_TEST_TOKEN"], options={"verify_signature": False})
with sync_engine(Settings()).begin() as db:
    db.execute(text("UPDATE users SET active=false WHERE issuer=:issuer AND subject=:subject"),
               {"issuer": claim["iss"], "subject": claim["sub"]})
"""
        compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "-e",
            "SYNTHETIC_TEST_TOKEN",
            "api",
            "python",
            "-",
            source=change,
            variables={"SYNTHETIC_TEST_TOKEN": token},
        )
        assert client.get("/api/v1/users/me", headers=headers).status_code == 403


def _browser_token(client, project, endpoint, username):
    import base64
    import hashlib
    import re
    import secrets
    from html import unescape
    from http.cookiejar import DefaultCookiePolicy
    from urllib.parse import parse_qs, urlsplit

    # Keycloak marks loopback login cookies Secure. The isolated HTTP fixture
    # mirrors browser loopback handling while retaining server cookie flags.
    assert urlsplit(endpoint).hostname == "127.0.0.1"
    client.cookies.jar.set_policy(DefaultCookiePolicy(secure_protocols=("https", "http")))
    verifier = secrets.token_urlsafe(55)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).decode().rstrip("=")
    state = secrets.token_urlsafe(12)
    flow = f"/realms/{project}/protocol/openid-connect"
    callback = f"{endpoint}/docs/oauth2-redirect"
    page = client.get(
        f"{flow}/auth",
        params={
            "client_id": "support-browser",
            "response_type": "code",
            "redirect_uri": callback,
            "scope": "openid",
            "state": state,
            "code_challenge_method": "S256",
            "code_challenge": challenge,
        },
    )
    assert page.status_code == 200
    form = next(form for form in re.findall(r"<form\b[^>]*>", page.text) if "kc-form-login" in form)
    action = unescape(re.search(r'action="([^"]+)"', form).group(1))
    assert action.startswith(f"{endpoint}/realms/{project}/login-actions/")
    login_request = client.build_request(
        "POST",
        action,
        data={"username": username, "password": os.environ["SUPPORT_BROWSER_PASSWORD"]},
    )
    client.cookies.set_cookie_header(login_request)
    login = client.send(login_request)
    assert login.status_code in (302, 303)
    location = login.headers["Location"]
    assert location.startswith(callback)
    parameters = parse_qs(urlsplit(location).query)
    assert parameters["state"] == [state]
    token_response = client.post(
        f"{flow}/token",
        data={
            "grant_type": "authorization_code",
            "client_id": "support-browser",
            "code": parameters["code"][0],
            "redirect_uri": callback,
            "code_verifier": verifier,
        },
    )
    assert token_response.status_code == 200
    return token_response.json()["access_token"]


def test_browser_pkce_provision_and_last_admin(infra):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from uuid import uuid4

    project, endpoint, _ = infra
    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        admin_token = _browser_token(client, project, endpoint, "synthetic-admin")
        client.cookies.clear()
        second_token = _browser_token(client, project, endpoint, "synthetic-reviewer")
        base = "/api/v1/users"
        admin = {"Authorization": f"Bearer {admin_token}"}
        second = {"Authorization": f"Bearer {second_token}"}
        user = client.get(f"{base}/me", headers=admin)
        assert user.status_code == 200 and user.json()["roles"] == ["super_admin"]
        admin_path = f"{base}/{user.json()['id']}"
        before = client.get(admin_path, headers=admin).json()
        existing = client.get(f"{base}/me", headers=second)
        previous = None
        if existing.status_code == 403:
            last = client.patch(
                admin_path,
                headers=admin,
                json={
                    "expected_version": before["version"],
                    "roles": [],
                    "active": False,
                },
            )
            assert last.status_code == 409 and last.json()["error"]["code"] == "last_administrator"
            enrollment = {**admin, "Idempotency-Key": str(uuid4())}
            command = {"access_token": second_token, "roles": ["super_admin"]}
            first = client.post(base, headers=enrollment, json=command)
            assert first.status_code == 201
            assert client.post(base, headers=enrollment, json=command).json() == first.json()
        elif existing.json()["roles"] != ["super_admin"]:
            existing_path = f"{base}/{existing.json()['id']}"
            previous = client.get(existing_path, headers=admin).json()
            granted = client.patch(
                existing_path,
                headers=admin,
                json={
                    "roles": ["super_admin"],
                    "expected_version": previous["version"],
                },
            )
            assert granted.status_code == 200, granted.text
        second_me = client.get(f"{base}/me", headers=second)
        assert second_me.status_code == 200 and second_me.json()["roles"] == ["super_admin"]
        second_path = f"{base}/{second_me.json()['id']}"
        other_before = client.get(second_path, headers=second).json()

    barrier = Barrier(2)

    def demote(path, headers, version):
        with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
            barrier.wait(timeout=5)
            return client.patch(
                path,
                headers=headers,
                json={
                    "expected_version": version,
                    "roles": ["ai_reviewer"],
                    "active": True,
                },
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(demote, admin_path, admin, before["version"])
        second_result = pool.submit(demote, second_path, second, other_before["version"])
        results = [first.result(), second_result.result()]
    assert sorted(result.status_code for result in results) == [200, 409]
    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        survivor = second if results[0].status_code == 200 else admin
        changed = results[0] if results[0].status_code == 200 else results[1]
        record = changed.json()
        assert record["roles"] == ["ai_reviewer"]
        response = client.patch(
            f"{base}/{record['id']}",
            headers=survivor,
            json={
                "expected_version": record["version"],
                "roles": ["super_admin"],
                "active": True,
            },
        )
        assert response.status_code == 200
        if previous is not None:
            current = client.get(second_path, headers=admin).json()
            restored = client.patch(
                second_path,
                headers=admin,
                json={
                    "roles": previous["roles"],
                    "departments": previous["departments"],
                    "expected_version": current["version"],
                },
            )
            assert restored.status_code == 200, restored.text


def test_live_keycloak_key_rotation(infra):
    import re
    from time import monotonic, sleep

    import jwt

    project, endpoint, compose = infra
    secret = os.environ.get("SUPPORT_TEST_KEYCLOAK_ADMIN_SECRET")
    if not secret:
        pytest.skip("Requires a temporary operator in the isolated Keycloak test realm")
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    script = """import os
import sys
from uuid import uuid4
import httpx
realm = os.environ["TEST_ROTATION_REALM"]
secret = os.environ["SUPPORT_TEST_KEYCLOAK_ADMIN_SECRET"]
with httpx.Client(base_url="http://keycloak:8080", timeout=5, trust_env=False) as client:
    token = client.post("/realms/master/protocol/openid-connect/token", data={
        "grant_type": "client_credentials", "client_id": "support-test-rotation",
        "client_secret": secret,
    })
    assert token.status_code == 200
    headers = {"Authorization": "Bearer " + token.json()["access_token"]}
    root = "/admin/realms/" + realm
    if sys.argv[1] == "remove":
        deleted = client.delete(root + "/components/" + sys.argv[2], headers=headers)
        assert deleted.status_code == 204
    else:
        details = client.get(root, headers=headers)
        assert details.status_code == 200
        result = client.post(root + "/components", headers=headers, json={
            "name": "isolated-rotation-" + uuid4().hex,
            "providerId": "rsa-generated",
            "providerType": "org.keycloak.keys.KeyProvider",
            "parentId": details.json()["id"],
            "config": {
                "priority": ["200"], "enabled": ["true"], "active": ["true"],
                "algorithm": ["RS256"], "keySize": ["2048"],
            },
        })
        assert result.status_code == 201
        print(result.headers["Location"].rsplit("/", 1)[-1])
"""

    def operator(*args):
        return compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "-e",
            "TEST_ROTATION_REALM",
            "-e",
            "SUPPORT_TEST_KEYCLOAK_ADMIN_SECRET",
            "api",
            "python",
            "-",
            *args,
            source=script,
            variables={
                "TEST_ROTATION_REALM": project,
                "SUPPORT_TEST_KEYCLOAK_ADMIN_SECRET": secret,
            },
        ).strip()

    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        original = _browser_token(client, project, endpoint, "synthetic-admin")
        assert (
            client.get(
                "/api/v1/users/me", headers={"Authorization": "Bearer " + original}
            ).status_code
            == 200
        )
        component = operator("create")
        assert re.fullmatch(r"[a-f0-9-]{36}", component)
        try:
            client.cookies.clear()
            rotated = _browser_token(client, project, endpoint, "synthetic-admin")
            assert (
                jwt.get_unverified_header(original)["kid"]
                != jwt.get_unverified_header(rotated)["kid"]
            )
            deadline = monotonic() + 12
            while monotonic() < deadline:
                outcome = client.get(
                    "/api/v1/users/me", headers={"Authorization": "Bearer " + rotated}
                )
                if outcome.status_code == 200:
                    break
                assert outcome.status_code == 401
                sleep(0.3)
            else:
                pytest.fail("Rotated Keycloak key was not accepted before the deadline.")
        finally:
            operator("remove", component)
