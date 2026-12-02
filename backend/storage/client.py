import os

import boto3
from botocore.config import Config
from fastapi import HTTPException


def storage_client(*, public: bool = False):
    required = ("S3_BUCKET", "S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY")
    if any(not os.getenv(name) for name in required):
        raise HTTPException(status_code=503, detail="Object storage is not configured")
    # Presigned URLs need the browser/host endpoint; backend checks use Docker's internal endpoint.
    endpoint = (
        (os.getenv("S3_PUBLIC_ENDPOINT_URL") or os.getenv("S3_ENDPOINT_URL"))
        if public
        else (os.getenv("S3_ENDPOINT_URL") or os.getenv("S3_PUBLIC_ENDPOINT_URL"))
    )
    options = {
        "service_name": "s3",
        "region_name": os.getenv("S3_REGION", "us-east-1"),
        "aws_access_key_id": os.environ["S3_ACCESS_KEY_ID"],
        "aws_secret_access_key": os.environ["S3_SECRET_ACCESS_KEY"],
        "config": Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    }
    if endpoint:
        options["endpoint_url"] = endpoint
    return boto3.client(**options)
