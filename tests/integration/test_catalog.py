from uuid import uuid4

import httpx
import pytest
from test_identity import _browser_token

pytestmark = [pytest.mark.m05, pytest.mark.integration]


def create_headers(auth):
    return {**auth, "Idempotency-Key": str(uuid4())}


def test_customers_archive_pagination_and_idempotency(infra):
    project, endpoint, _ = infra
    base = "/api/v1/customers"
    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        token = _browser_token(client, project, endpoint, "synthetic-admin")
        auth = {"Authorization": f"Bearer {token}"}
        assert client.get(base).status_code == 401
        payload = {"display_name": "مشتری آزمایشی", "metadata": {"نوع": "آزمایش"}}
        headers = create_headers(auth)
        created = client.post(base, headers=headers, json=payload)
        assert created.status_code == 201
        record = created.json()
        assert client.post(base, headers=headers, json=payload).json() == record
        assert (
            client.post(
                base, headers=headers, json={**payload, "display_name": "مغایر"}
            ).status_code
            == 409
        )
        assert client.post(base, headers=create_headers(auth), json=payload).status_code == 201
        page = client.get(base, headers=auth, params={"limit": 1, "active": True}).json()
        assert len(page["items"]) == 1 and page["next_cursor"]
        cursor = page["next_cursor"]
        next_page = client.get(
            base,
            headers=auth,
            params={
                "limit": 1,
                "active": True,
                "cursor": cursor,
            },
        ).json()
        assert next_page["items"][0]["id"] != page["items"][0]["id"]
        assert (
            client.get(
                base,
                headers=auth,
                params={
                    "active": False,
                    "cursor": cursor,
                },
            ).status_code
            == 422
        )
        url = f"{base}/{record['id']}"
        changed = client.patch(
            url,
            headers=auth,
            json={
                "expected_version": record["version"],
                "archived": True,
            },
        )
        assert changed.status_code == 200 and changed.json()["archived_at"]
        assert (
            client.patch(
                url,
                headers=auth,
                json={
                    "expected_version": record["version"],
                    "display_name": "دوباره",
                },
            ).status_code
            == 409
        )
        assert client.get(url, headers=auth).json()["display_name"] == payload["display_name"]


def test_policy_snapshots_and_seed_preserve_history(infra):
    project, endpoint, compose = infra
    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        token = _browser_token(client, project, endpoint, "synthetic-admin")
        auth = {"Authorization": f"Bearer {token}"}
        dept_path = "/api/v1/departments"
        policy_path = "/api/v1/routing-policies"
        departments = client.get(dept_path, headers=auth).json()["items"]
        assert len(departments) == 10
        logistics = next(item for item in departments if item["code"] == "logistics")
        dept_url = f"{dept_path}/{logistics['id']}"
        policies = client.get(policy_path, headers=auth).json()["items"]
        original = next(item for item in policies if item["revision"] == 1)
        data = {"name": "مسیر نمونه", "threshold": 0.85, "department_codes": ["logistics"]}
        proposal = client.post(policy_path, headers=create_headers(auth), json=data)
        assert proposal.status_code == 201
        proposal_id = proposal.json()["id"]
        changed = client.patch(
            dept_url,
            headers=auth,
            json={
                "expected_version": logistics["version"],
                "active": False,
                "name": "نام ویرایش‌شده",
            },
        )
        assert changed.status_code == 200
        try:
            assert (
                client.post(
                    f"{policy_path}/{proposal_id}/activate",
                    headers=create_headers(auth),
                ).status_code
                == 409
            )
            assert (
                client.post(
                    policy_path,
                    headers=create_headers(auth),
                    json=data,
                ).status_code
                == 422
            )
            for _ in range(2):
                assert "initialized" in compose(
                    "run",
                    "--rm",
                    "--no-deps",
                    "api",
                    "python",
                    "-m",
                    "support_ai.seed",
                )
            refreshed = client.get(dept_url, headers=auth).json()
            assert refreshed["name"] == "نام ویرایش‌شده" and not refreshed["active"]
            assert client.get(f"{policy_path}/{original['id']}", headers=auth).json() == original
        finally:
            restored = client.patch(
                dept_url,
                headers=auth,
                json={
                    "expected_version": changed.json()["version"],
                    "active": True,
                    "name": logistics["name"],
                },
            )
            assert restored.status_code == 200
        previous = next(item for item in policies if item["active"])
        key = create_headers(auth)
        activated = client.post(f"{policy_path}/{proposal_id}/activate", headers=key)
        assert activated.status_code == 200 and activated.json()["active"]
        assert (
            client.post(
                f"{policy_path}/{proposal_id}/activate",
                headers=key,
            ).json()
            == activated.json()
        )
        assert (
            client.post(
                f"{policy_path}/{previous['id']}/activate",
                headers=create_headers(auth),
            ).status_code
            == 200
        )


def test_department_scope_is_applied_to_list_detail_and_role_changes(infra):
    project, endpoint, _ = infra
    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        admin_token = _browser_token(client, project, endpoint, "synthetic-admin")
        client.cookies.clear()
        employee_token = _browser_token(client, project, endpoint, "synthetic-reviewer")
        admin = {"Authorization": f"Bearer {admin_token}"}
        employee = {"Authorization": f"Bearer {employee_token}"}
        departments = client.get("/api/v1/departments", headers=admin).json()["items"]
        allowed, forbidden = (departments[0]["id"], departments[1]["id"])
        command = {"roles": ["department_employee"], "departments": [allowed]}
        me = client.get("/api/v1/users/me", headers=employee)
        if me.status_code == 403:
            changed = client.post(
                "/api/v1/users",
                headers=create_headers(admin),
                json={
                    **command,
                    "access_token": employee_token,
                },
            )
        else:
            path = f"/api/v1/users/{me.json()['id']}"
            stored = client.get(path, headers=admin).json()
            changed = client.patch(
                path,
                headers=admin,
                json={
                    **command,
                    "expected_version": stored["version"],
                },
            )
        assert changed.status_code in (200, 201)
        record = changed.json()
        try:
            result = client.get("/api/v1/departments", headers=employee)
            assert result.status_code == 200
            assert [item["id"] for item in result.json()["items"]] == [allowed]
            assert client.get(f"/api/v1/departments/{allowed}", headers=employee).status_code == 200
            assert (
                client.get(f"/api/v1/departments/{forbidden}", headers=employee).status_code == 404
            )
            assert client.get("/api/v1/customers", headers=employee).status_code == 403
            assert client.get("/api/v1/routing-policies", headers=employee).status_code == 403
        finally:
            restored = client.patch(
                f"/api/v1/users/{record['id']}",
                headers=admin,
                json={
                    "roles": ["super_admin"],
                    "expected_version": record["version"],
                },
            )
            assert restored.status_code == 200


def test_only_one_concurrent_edit_with_same_expected_version(infra):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    project, endpoint, _ = infra
    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        token = _browser_token(client, project, endpoint, "synthetic-admin")
        auth = {"Authorization": f"Bearer {token}"}
        response = client.post(
            "/api/v1/customers",
            headers=create_headers(auth),
            json={
                "display_name": "همزمانی",
            },
        )
        assert response.status_code == 201
        customer = response.json()

    barrier = Barrier(2)
    url = f"/api/v1/customers/{customer['id']}"

    def edit(name):
        with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
            barrier.wait(timeout=5)
            return client.patch(
                url,
                headers=auth,
                json={
                    "display_name": name,
                    "expected_version": customer["version"],
                },
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(edit, ("نسخه یک", "نسخه دو")))
    assert sorted(outcome.status_code for outcome in outcomes) == [200, 409]
    expected = next(outcome.json() for outcome in outcomes if outcome.status_code == 200)
    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        assert client.get(url, headers=auth).json() == expected
