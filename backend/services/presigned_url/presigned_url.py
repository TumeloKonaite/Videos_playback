import os

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException

from backend.settings import PRESIGNED_URL_EXPIRES_SECONDS
from backend.storage.client import storage_client


def create_presigned_upload_url(object_key: str, content_type: str, file_size: int) -> str:
    try:
        # Sign a direct-to-storage PUT so the video bytes do not pass through the API.
        client = storage_client(public=True)
        return client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": os.environ["S3_BUCKET"],
                # Bind the URL to this server-generated object key and declared upload metadata.
                "Key": object_key,
                "ContentType": content_type,
                "ContentLength": file_size,
            },
            # Keep the upload permission temporary; the client must send the signed headers.
            ExpiresIn=PRESIGNED_URL_EXPIRES_SECONDS,
        )
    except HTTPException:
        raise
    except (BotoCoreError, ClientError, ValueError) as exc:
        # Report storage/signing failures as service unavailable without exposing provider details.
        raise HTTPException(status_code=503, detail="Object storage is unavailable") from exc
