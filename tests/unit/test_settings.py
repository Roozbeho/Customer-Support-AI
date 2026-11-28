import pytest
from pydantic import ValidationError

from support_ai.settings import Settings

pytestmark = [pytest.mark.m01, pytest.mark.unit]


@pytest.mark.parametrize(
    "overrides",
    [
        {"environment": "dev"},
        {"test_faults": True},
        {"database_url": "sqlite:///local"},
        {"database_url": "postgresql+psycopg://host/db"},
        {"rabbitmq_url": "http://localhost/vhost"},
        {"s3_endpoint_url": "https://user:secret@host"},
        {"oidc_issuer": "https://host/realms/support?debug=1"},
        {"max_audio_bytes": 0},
        {"upload_concurrency": 0},
        {"max_audio_seconds": 901},
        {"storage_bucket": "INVALID"},
        {"environment": "test"},
        {"environment": "production"},
        {"environment": "production", "mock_providers": False},
    ],
)
def test_invalid_or_unsafe_configuration(overrides):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **overrides)


def test_isolated_profile():
    settings = Settings(
        _env_file=None,
        environment="test",
        test_project="support-test-12abcdef",
        database_url="postgresql+psycopg://user:fictitious@postgres/support_test_12abcdef",
        rabbitmq_url="amqp://user:fictitious@rabbitmq/support-test-12abcdef",
        redis_url="redis://redis/0",
        redis_namespace="support-test-12abcdef",
        storage_bucket="support-test-12abcdef",
        s3_endpoint_url="http://s3:8080",
        oidc_issuer="http://localhost:18081/realms/support-test-12abcdef",
        oidc_jwks_url="http://keycloak:8080/realms/support-test-12abcdef/protocol/openid-connect/certs",
    )
    assert settings.environment == "test"
    assert "fictitious" not in repr(settings)


def test_invalid_inputs_are_hidden_in_diagnostics():
    with pytest.raises(ValidationError) as failure:
        Settings(_env_file=None, database_url="incorrect-sensitive-value")
    assert "incorrect-sensitive-value" not in str(failure.value)
