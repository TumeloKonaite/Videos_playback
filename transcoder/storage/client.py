import os
import json
from pathlib import Path

import boto3
from botocore.config import Config


def storage_client():
    access_key_id, secret_access_key = _storage_credentials()
    return boto3.client(
        "s3",
        endpoint_url=os.getenv("S3_ENDPOINT_URL"),
        region_name=os.getenv("S3_REGION", "us-east-1"),
        aws_access_key_id=access_key_id,
        aws_secret_access_key=secret_access_key,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def _storage_credentials() -> tuple[str | None, str | None]:
    credentials_file = os.getenv("S3_CREDENTIALS_FILE")
    if credentials_file and Path(credentials_file).is_file():
        with Path(credentials_file).open(encoding="utf-8") as file:
            credentials = json.load(file)
        return credentials.get("access_key_id"), credentials.get("secret_access_key")
    return os.getenv("S3_ACCESS_KEY_ID"), os.getenv("S3_SECRET_ACCESS_KEY")
