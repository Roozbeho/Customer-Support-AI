"""One-shot private bucket initialization from an isolated storage-control peer."""

import json
import os

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

bucket = os.environ["STORAGE_BUCKET"]
client = boto3.client(
    "s3",
    endpoint_url="http://seaweedfs:8333",
    region_name="us-east-1",
    aws_access_key_id="bootstrap",
    aws_secret_access_key=os.environ["STORAGE_ADMIN_SECRET"],
    config=Config(
        signature_version="s3v4",
        s3={"addressing_style": "path"},
        connect_timeout=3,
        read_timeout=5,
        retries={"max_attempts": 2, "mode": "standard"},
    ),
)
try:
    client.head_bucket(Bucket=bucket)
except ClientError as error:
    if error.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
        raise
    client.create_bucket(Bucket=bucket)
blocking = {
    "BlockPublicAcls": True,
    "IgnorePublicAcls": True,
    "BlockPublicPolicy": True,
    "RestrictPublicBuckets": True,
}
client.put_public_access_block(Bucket=bucket, PublicAccessBlockConfiguration=blocking)
if client.get_public_access_block(Bucket=bucket)["PublicAccessBlockConfiguration"] != blocking:
    raise RuntimeError("Effective public access block differs from the configured block.")
policy = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Deny",
            "Principal": {"AWS": "arn:aws:iam::000000000000:user/upload"},
            "Action": "s3:DeleteObject",
            "Resource": f"arn:aws:s3:::{bucket}/calls/*",
        }
    ],
}
client.put_bucket_policy(Bucket=bucket, Policy=json.dumps(policy))
if json.loads(client.get_bucket_policy(Bucket=bucket)["Policy"]) != policy:
    raise RuntimeError("Effective bucket policy differs from the configured policy.")
client.head_bucket(Bucket=bucket)
print("Private bucket creation and effective public access block verified.")
