import httpx
import pytest

pytestmark = [pytest.mark.m02, pytest.mark.integration]


def test_edge_liveness_discovery_and_private_paths(infra):
    project, endpoint, _ = infra
    with httpx.Client(base_url=endpoint, timeout=5, trust_env=False) as client:
        assert client.get("/health/live").json() == {"status": "ok"}
        assert client.get("/openapi.json").json()["info"]["version"] == "1.0.0"
        for path in ("/metrics", "/health/dependencies", "/admin", "/realms/master"):
            assert client.get(path).status_code == 404
        response = client.get(f"/realms/{project}/.well-known/openid-configuration")
        assert response.status_code == 200
        assert response.json()["issuer"] == f"{endpoint}/realms/{project}"


def test_edge_rejects_oversized_body(infra):
    _, endpoint, _ = infra
    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        result = client.post(
            "/api/v1/calls",
            content=b"0" * (33 * 1024 * 1024 + 1),
        )
    assert result.status_code == 413
    assert result.json()["error"]["code"] == "payload_too_large"


def test_service_ports_and_data_plane(infra):
    _, _, compose = infra
    assert compose("exec", "-T", "redis", "redis-cli", "ping").strip() == "PONG"
    assert compose("exec", "-T", "rabbitmq", "rabbitmq-diagnostics", "-q", "ping").strip()
    assert "accepting connections" in compose("exec", "-T", "postgres", "pg_isready")
    assert "127.0.0.1" in compose("port", "edge", "8080")
    for host in ("seaweedfs", "postgres", "rabbitmq", "redis", "s3"):
        compose(
            "exec",
            "-T",
            "edge",
            "sh",
            "-ec",
            'if getent hosts "$1"; then exit 1; fi',
            "assert-isolated",
            host,
        )


def test_app_network_clients_use_live_dependencies(infra):
    _, _, compose = infra
    probe = """from kombu import Connection
from psycopg import connect
from redis import Redis

from support_ai.settings import Settings

config = Settings()
url = config.database_url.get_secret_value().replace("postgresql+psycopg", "postgresql")
with connect(url, connect_timeout=3) as db:
    assert db.execute("SELECT current_database(), current_user").fetchone() == (
        config.test_project.replace("-", "_"), "support_app",
    )
with Redis.from_url(config.redis_url.get_secret_value(), socket_connect_timeout=3) as cache:
    assert cache.ping()
with Connection(config.rabbitmq_url.get_secret_value(), connect_timeout=3) as broker:
    broker.connect()
    assert broker.connected
print("PostgreSQL, Redis, and RabbitMQ live client connections verified.")
"""
    result = compose("exec", "-T", "api", "python", "-", source=probe)
    assert "live client connections verified" in result
