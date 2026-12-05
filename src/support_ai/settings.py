import re
from typing import Annotated, Literal, Self
from urllib.parse import SplitResult, urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_TEST_PROJECT = re.compile(r"support-test-[a-f0-9]{8,24}")
_BUCKET = re.compile(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="SUPPORT_AI_",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
        validate_default=True,
    )

    environment: Literal["development", "test", "production"] = "development"
    mock_providers: bool = True
    debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    test_project: str | None = None
    test_faults: bool = False
    ml_socket: str | None = None
    gapgpt_proxy: Literal["http://gapgpt-proxy:8080"] | None = None
    gapgpt_live_enabled: bool = False
    gapgpt_customer_export: bool = False
    gapgpt_fixture_sha256: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")] | None = None
    gapgpt_api_key_file: str | None = Field(default=None, repr=False)
    gapgpt_ledger: str | None = None

    database_url: SecretStr = SecretStr(
        "postgresql+psycopg://support_dev:local-dev-only@postgres/support_dev"
    )
    rabbitmq_url: SecretStr = SecretStr("amqp://support_dev:local-dev-only@rabbitmq/support-dev")
    redis_url: SecretStr = SecretStr("redis://redis/0")
    redis_namespace: str = "support-dev"
    storage_bucket: str = "support-dev"
    s3_endpoint_url: str = "http://s3:8080"
    s3_region: str = "us-east-1"
    s3_access_key_file: str | None = Field(default=None, repr=False)
    s3_maintenance_secret_file: str | None = Field(default=None, repr=False)
    s3_uploader_secret_file: str | None = Field(default=None, repr=False)
    s3_reader_secret_file: str | None = Field(default=None, repr=False)
    s3_secret_key_file: str | None = Field(default=None, repr=False)
    oidc_issuer: str = "http://localhost:18080/realms/support-dev"
    oidc_jwks_url: str = "http://keycloak:8080/realms/support-dev/protocol/openid-connect/certs"
    oidc_audience: str = "support-api"
    frontend_origin: str | None = None
    oidc_allowed_clients: tuple[str, ...] = ("support-browser", "support-ingest")

    oidc_service_clients: tuple[str, ...] = ("support-ingest",)

    max_audio_bytes: Annotated[int, Field(gt=0, le=32 * 1024 * 1024)] = 32 * 1024 * 1024
    max_audio_seconds: Annotated[int, Field(gt=0, le=900)] = 900
    upload_concurrency: Annotated[int, Field(gt=0, le=16)] = 2
    command_replay_hours: Annotated[int, Field(gt=0, le=168)] = 24
    pending_work_cap: Annotated[int, Field(gt=0, le=10000)] = 100
    pool_size: Annotated[int, Field(gt=0, le=20)] = 5
    statement_timeout_ms: Annotated[int, Field(ge=100, le=60000)] = 5000

    @field_validator("s3_endpoint_url", "oidc_issuer", "oidc_jwks_url")
    @classmethod
    def http_url(cls, value: str) -> str:
        parts = _parsed_url(value)
        if (
            parts.scheme not in {"http", "https"}
            or parts.username is not None
            or parts.netloc.endswith("@")
        ):
            raise ValueError("A trusted HTTP endpoint without user information is required.")
        return value

    @field_validator("storage_bucket")
    @classmethod
    def bucket_name(cls, value: str) -> str:
        if not _BUCKET.fullmatch(value):
            raise ValueError("Invalid private bucket name.")
        return value

    @model_validator(mode="after")
    def validate_profile(self) -> Self:
        if self.frontend_origin is not None:
            origin = _parsed_url(self.frontend_origin)
            if (
                self.frontend_origin != f"{origin.scheme}://{origin.netloc}"
                or origin.username is not None
                or not (
                    origin.scheme == "https"
                    or (
                        origin.scheme == "http"
                        and self.environment in ("development", "test")
                        and origin.hostname == "127.0.0.1"
                    )
                )
            ):
                raise ValueError("The SPA requires an exact HTTPS or test loopback origin.")
        db = _parsed_url(self.database_url.get_secret_value())
        broker = _parsed_url(self.rabbitmq_url.get_secret_value())
        redis = _parsed_url(self.redis_url.get_secret_value())
        if (
            db.scheme != "postgresql+psycopg"
            or not db.username
            or not db.password
            or not db.path[1:]
        ):
            raise ValueError("A database, user and password using postgresql+psycopg are required.")
        if (
            broker.scheme not in {"amqp", "amqps"}
            or not broker.username
            or not broker.password
            or not broker.path[1:]
        ):
            raise ValueError("A broker vhost and credentials using AMQP are required.")
        if redis.scheme not in {"redis", "rediss"}:
            raise ValueError("A Redis URL is required.")
        if (
            not self.oidc_audience
            or not self.oidc_allowed_clients
            or not all(self.oidc_allowed_clients)
        ):
            raise ValueError("OIDC audience and allowed clients are required.")
        if not set(self.oidc_service_clients) <= set(self.oidc_allowed_clients):
            raise ValueError("OIDC service clients must be allowed clients.")
        if self.environment == "test":
            project = self.test_project
            if (
                project is None
                or not _TEST_PROJECT.fullmatch(project)
                or db.hostname != "postgres"
                or db.path != "/" + project.replace("-", "_")
                or broker.hostname != "rabbitmq"
                or broker.path != "/" + project
                or redis.hostname != "redis"
                or self.redis_namespace != project
                or self.storage_bucket != project
                or urlsplit(self.s3_endpoint_url).hostname != "s3"
                or urlsplit(self.oidc_issuer).path != f"/realms/{project}"
                or urlsplit(self.oidc_jwks_url).hostname != "keycloak"
                or urlsplit(self.oidc_jwks_url).path
                != f"/realms/{project}/protocol/openid-connect/certs"
            ):
                raise ValueError(
                    "Test mode requires a dedicated Compose project and scoped targets."
                )
        elif self.test_project is not None or self.test_faults:
            raise ValueError("Test project identity is restricted to test mode.")

        if self.test_faults and not self.mock_providers:
            raise ValueError("Fixture faults require mock providers.")
        if self.gapgpt_live_enabled and (
            self.environment != "test"
            or self.mock_providers
            or self.test_faults
            or not all(
                (
                    self.gapgpt_proxy,
                    self.gapgpt_fixture_sha256,
                    self.gapgpt_api_key_file,
                    self.gapgpt_ledger,
                )
            )
        ):
            raise ValueError("GapGPT live mode requires a real isolated synthetic test binding.")
        if self.gapgpt_customer_export and (
            self.environment == "test"
            or self.mock_providers
            or self.gapgpt_live_enabled
            or self.gapgpt_fixture_sha256 is not None
            or self.gapgpt_ledger is not None
            or bool(self.gapgpt_proxy) != bool(self.gapgpt_api_key_file)
        ):
            raise ValueError("GapGPT customer export requires a separate real deployment binding.")
        if self.environment == "production":
            if (
                self.mock_providers
                or self.debug
                or self.log_level == "DEBUG"
                or db.password == "local-dev-only"
                or broker.password == "local-dev-only"
                or not self.oidc_issuer.startswith("https://")
                or not self.s3_access_key_file
                or not self.s3_secret_key_file
            ):
                raise ValueError("Unsafe production configuration.")
        return self


def _parsed_url(value: str) -> SplitResult:
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        raise ValueError("Invalid connection URL.") from None
    if not parts.hostname or parts.fragment or parts.query or port == 0:
        raise ValueError("Invalid connection URL.")
    if any(ord(character) <= 32 or ord(character) == 127 for character in value):
        raise ValueError("Invalid connection URL.")
    return parts
