"""Private S3 operations with a provider-neutral boundary."""

import base64
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO, Literal, Protocol

import boto3  # type: ignore[import-untyped]
from botocore.config import Config  # type: ignore[import-untyped]
from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

StorageErrorCode = Literal["missing", "denied", "conflict", "corrupt", "unavailable"]


@dataclass(frozen=True, slots=True)
class ObjectReference:
    bucket: str
    key: str


@dataclass(frozen=True, slots=True)
class ObjectMetadata:
    size: int
    content_type: str
    sha256: str | None


class StorageError(Exception):
    def __init__(self, code: StorageErrorCode) -> None:
        super().__init__(code)
        self.code = code


class ObjectStorage(Protocol):
    def write(
        self, reference: ObjectReference, stream: BinaryIO, metadata: ObjectMetadata
    ) -> None: ...

    def head(self, reference: ObjectReference) -> ObjectMetadata: ...

    def open(
        self, reference: ObjectReference, byte_range: tuple[int, int] | None = None
    ) -> BinaryIO: ...

    def delete(self, reference: ObjectReference) -> None: ...

    def inventory(
        self, bucket: str, prefix: str, cursor: str | None = None, *, limit: int = 100
    ) -> tuple[list[ObjectReference], str | None]: ...


class S3Storage:
    def __init__(self, endpoint: str, region: str, access_key: str, secret: str) -> None:
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=3,
                read_timeout=7,
                retries={"max_attempts": 0},
                proxies={},
            ),
        )

    @classmethod
    def from_file(cls, endpoint: str, region: str, access_key: str, path: Path) -> "S3Storage":
        with path.open("r", encoding="ascii") as secret:
            token = secret.read(257).strip()
        if not 1 <= len(token) <= 256 or not token.isascii():
            raise ValueError("Invalid S3 credential.")
        return cls(endpoint, region, access_key, token)

    def close(self) -> None:
        self._client.close()

    def _request(self, operation: str, **params: Any) -> Any:
        try:
            return getattr(self._client, operation)(**params)
        except ClientError as error:
            status = error.response["ResponseMetadata"]["HTTPStatusCode"]
            code = error.response["Error"]["Code"]
            if status == 404:
                raise StorageError("missing") from None
            if status in (401, 403):
                raise StorageError("denied") from None
            if status in (409, 412):
                raise StorageError("conflict") from None
            if code in {"BadDigest", "InvalidDigest", "XAmzContentSHA256Mismatch"}:
                raise StorageError("corrupt") from None
            raise StorageError("unavailable") from None
        except BotoCoreError:
            raise StorageError("unavailable") from None

    def write(self, reference: ObjectReference, stream: BinaryIO, metadata: ObjectMetadata) -> None:
        if metadata.sha256 is None:
            raise ValueError("An expected SHA-256 is required.")
        stream.seek(0)
        digest = base64.b64encode(bytes.fromhex(metadata.sha256)).decode()
        self._request(
            "put_object",
            Bucket=reference.bucket,
            Key=reference.key,
            Body=stream,
            ContentLength=metadata.size,
            ContentType=metadata.content_type,
            IfNoneMatch="*",
            ChecksumSHA256=digest,
            Metadata={"sha256": metadata.sha256},
        )

    def head(self, reference: ObjectReference) -> ObjectMetadata:
        value = self._request("head_object", Bucket=reference.bucket, Key=reference.key)
        return ObjectMetadata(
            value["ContentLength"],
            value["ContentType"],
            value["Metadata"].get("sha256"),
        )

    def open(
        self, reference: ObjectReference, byte_range: tuple[int, int] | None = None
    ) -> BinaryIO:
        options = {} if byte_range is None else {"Range": f"bytes={byte_range[0]}-{byte_range[1]}"}
        result = self._request(
            "get_object",
            Bucket=reference.bucket,
            Key=reference.key,
            **options,
        )
        body: BinaryIO = result["Body"]
        return body

    def delete(self, reference: ObjectReference) -> None:
        self._request("delete_object", Bucket=reference.bucket, Key=reference.key)

    def inventory(
        self, bucket: str, prefix: str, cursor: str | None = None, *, limit: int = 100
    ) -> tuple[list[ObjectReference], str | None]:
        if not 1 <= limit <= 100:
            raise ValueError("Invalid inventory page size.")
        options = {} if cursor is None else {"ContinuationToken": cursor}
        page = self._request(
            "list_objects_v2",
            Bucket=bucket,
            Prefix=prefix,
            MaxKeys=limit,
            **options,
        )
        return (
            [ObjectReference(bucket, item["Key"]) for item in page.get("Contents", ())],
            page.get("NextContinuationToken"),
        )


def verify_object(
    storage: ObjectStorage,
    reference: ObjectReference,
    expected: ObjectMetadata,
) -> None:
    if storage.head(reference) != expected:
        raise StorageError("corrupt")
    observed = hashlib.sha256()
    count = 0
    with storage.open(reference) as original:
        while data := original.read(65536):
            count += len(data)
            if count > expected.size:
                raise StorageError("corrupt")
            observed.update(data)
    if count != expected.size or observed.hexdigest() != expected.sha256:
        raise StorageError("corrupt")
