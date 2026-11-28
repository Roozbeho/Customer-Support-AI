"""Live boto3 probe executed inside the private storage client network."""

import base64
import hashlib
import io
import os
import socket
import sys
from concurrent.futures import ThreadPoolExecutor
from time import sleep

import boto3
import httpx
from botocore import UNSIGNED
from botocore.config import Config
from botocore.exceptions import ClientError

bucket = os.environ["STORAGE_BUCKET"]
endpoint = "http://s3:8080"
body = b"synthetic-storage-verification" * 2048
sha = hashlib.sha256(body).digest()
checksum = base64.b64encode(sha).decode()
metadata = {"sha256": sha.hex(), "fixture": "synthetic"}
key = "calls/m02/durable.wav"


def client(identity, secret, signature="s3v4"):
    return boto3.client(
        "s3",
        region_name="us-east-1",
        endpoint_url=endpoint,
        aws_access_key_id=identity,
        aws_secret_access_key=secret,
        config=Config(
            signature_version=signature,
            s3={"addressing_style": "path"},
            connect_timeout=3,
            read_timeout=7,
            retries={"max_attempts": 0},
        ),
    )


def deny(fn, *statuses):
    try:
        fn()
    except ClientError as error:
        status = error.response["ResponseMetadata"]["HTTPStatusCode"]
        assert status in statuses, (status, error.response["Error"]["Code"])
    else:
        raise AssertionError("Operation unexpectedly permitted")


def put(client, object_key, digest=checksum):
    return client.put_object(
        Bucket=bucket,
        Key=object_key,
        Body=io.BytesIO(body),
        ContentLength=len(body),
        ContentType="audio/wav",
        Metadata=metadata,
        ChecksumSHA256=digest,
        IfNoneMatch="*",
    )


def readback(reader):
    stored = reader.head_object(Bucket=bucket, Key=key)
    assert stored["Metadata"] == metadata
    assert stored["ContentType"] == "audio/wav"
    assert stored["ContentLength"] == len(body)
    with reader.get_object(Bucket=bucket, Key=key)["Body"] as stream:
        assert hashlib.sha256(stream.read()).digest() == sha
    with reader.get_object(Bucket=bucket, Key=key, Range="bytes=1-12")["Body"] as stream:
        assert stream.read() == body[1:13]


def policy_checks(reader, uploader, maintenance):
    deny(lambda: client("", "", UNSIGNED).get_object(Bucket=bucket, Key=key), 403)
    deny(lambda: client("reader", "bad-signature").get_object(Bucket=bucket, Key=key), 403)
    deny(lambda: put(reader, "calls/m02/denied"), 403)
    deny(lambda: put(uploader, "restricted/m02"), 403)
    deny(lambda: uploader.delete_object(Bucket=bucket, Key=key), 403)
    deny(lambda: reader.get_object(Bucket="unrelated-bucket", Key=key), 403, 404)
    deny(lambda: uploader.list_objects_v2(Bucket=bucket), 403)
    deny(lambda: uploader.put_object_acl(Bucket=bucket, Key=key, ACL="public-read"), 403)
    deny(lambda: maintenance.put_bucket_policy(Bucket=bucket, Policy="{}"), 403)
    with httpx.Client(trust_env=False, timeout=3) as http:
        for path in ("/", "/?Action=GetCallerIdentity", "/tables", f"/{bucket}?policy"):
            assert http.get(endpoint + path).status_code in (403, 404)
    try:
        socket.getaddrinfo("seaweedfs", 9333)
    except socket.gaierror:
        pass
    else:
        raise AssertionError("Storage control network resolved from runtime client")


def multipart(uploader, maintenance):
    multi_key = "calls/m02/multipart"
    upload_id = uploader.create_multipart_upload(Bucket=bucket, Key=multi_key)["UploadId"]
    part = uploader.upload_part(
        Bucket=bucket, Key=multi_key, PartNumber=1, UploadId=upload_id, Body=body
    )
    assert (
        uploader.list_parts(Bucket=bucket, Key=multi_key, UploadId=upload_id)["Parts"][0]["ETag"]
        == part["ETag"]
    )
    uploader.complete_multipart_upload(
        Bucket=bucket,
        Key=multi_key,
        UploadId=upload_id,
        MultipartUpload={"Parts": [{"PartNumber": 1, "ETag": part["ETag"]}]},
    )
    with uploader.get_object(Bucket=bucket, Key=multi_key)["Body"] as stream:
        assert stream.read() == body
    abort_key = "calls/m02/incomplete"
    pending = uploader.create_multipart_upload(Bucket=bucket, Key=abort_key)["UploadId"]
    uploader.upload_part(Bucket=bucket, Key=abort_key, PartNumber=1, UploadId=pending, Body=body)
    assert any(
        pending == upload["UploadId"]
        for upload in maintenance.list_multipart_uploads(Bucket=bucket).get("Uploads", [])
    )
    uploader.abort_multipart_upload(Bucket=bucket, Key=abort_key, UploadId=pending)
    deny(lambda: uploader.list_parts(Bucket=bucket, Key=abort_key, UploadId=pending), 404)
    deny(lambda: maintenance.head_object(Bucket=bucket, Key=abort_key), 404)
    maintenance.delete_object(Bucket=bucket, Key=multi_key)


def presigns(reader):
    url = reader.generate_presigned_url("get_object", {"Bucket": bucket, "Key": key}, ExpiresIn=2)
    with httpx.Client(trust_env=False, timeout=4) as http:
        assert http.get(url).content == body
        assert http.get(url.replace("/durable.wav?", "/different.wav?")).status_code == 403
        sleep(3)
        assert http.get(url).status_code == 403


def qualify():
    uploader = client("upload", os.environ["STORAGE_UPLOAD_SECRET"])
    reader = client("reader", os.environ["STORAGE_READ_SECRET"])
    maintenance = client("maintenance", os.environ["STORAGE_MAINT_SECRET"])
    maintenance.delete_object(Bucket=bucket, Key=key)
    put(uploader, key)
    readback(reader)
    deny(lambda: put(uploader, key), 412, 409)
    wrong = base64.b64encode(b"\x00" * 32).decode()
    deny(lambda: put(uploader, "calls/m02/bad-checksum", wrong), 400)
    deny(lambda: maintenance.head_object(Bucket=bucket, Key="calls/m02/bad-checksum"), 404)
    policy_checks(reader, uploader, maintenance)
    race_key = "calls/m02/race"

    def compete():
        try:
            put(uploader, race_key)
        except ClientError as error:
            assert error.response["ResponseMetadata"]["HTTPStatusCode"] in (409, 412)
            return False
        return True

    maintenance.delete_object(Bucket=bucket, Key=race_key)
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(pool.map(lambda _: compete(), range(2))) == 1
    pages = maintenance.get_paginator("list_objects_v2").paginate(
        Bucket=bucket, Prefix="calls/m02/", PaginationConfig={"PageSize": 1}
    )
    assert {item["Key"] for page in pages for item in page["Contents"]} >= {key, race_key}
    maintenance.delete_object(Bucket=bucket, Key=race_key)
    multipart(uploader, maintenance)
    presigns(reader)
    print("SDK storage compatibility checks passed.")


if sys.argv[1] == "readback":
    readback(client("reader", os.environ["STORAGE_READ_SECRET"]))
    print("Stored original digest and metadata retained.")
else:
    qualify()
