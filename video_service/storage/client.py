import os
import json
from pathlib import Path

import boto3
from botocore.config import Config
from fastapi import HTTPException


def storage_client(*, public: bool = False):
    credentials = _storage_credentials()
    if not os.getenv("S3_BUCKET") or not credentials[0] or not credentials[1]:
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
        "aws_access_key_id": credentials[0],
        "aws_secret_access_key": credentials[1],
        "config": Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    }
    if endpoint:
        options["endpoint_url"] = endpoint
    return boto3.client(**options)


def _storage_credentials() -> tuple[str | None, str | None]:
    credentials_file = os.getenv("S3_CREDENTIALS_FILE")
    if credentials_file and Path(credentials_file).is_file():
        with Path(credentials_file).open(encoding="utf-8") as file:
            credentials = json.load(file)
        return credentials.get("access_key_id"), credentials.get("secret_access_key")
    return os.getenv("S3_ACCESS_KEY_ID"), os.getenv("S3_SECRET_ACCESS_KEY")
