import os
import uuid
import json
import logging
from datetime import datetime, timezone

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException
from sqlalchemy import select

from backend.api.schema import UploadRequest, UploadResponse, UploadStatusResponse
from backend.repository.database import SessionLocal
from backend.repository.models import Upload, UploadOutboxEvent
from backend.services.presigned_url.presigned_url import create_presigned_upload_url
from backend.storage.client import storage_client
from backend.settings import (
    ALLOWED_CONTENT_TYPES,
    MAX_UPLOAD_SIZE_BYTES,
    PRESIGNED_URL_EXPIRES_SECONDS,
)

logger = logging.getLogger(__name__)


def request_video_upload(request: UploadRequest) -> UploadResponse:
    # Normalize the declared media type before checking the configured allowlist.
    content_type = request.content_type.strip().lower()
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail="Unsupported video content type")
    if request.file_size > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds the maximum upload size")

    # Keep storage paths independent of the client-supplied filename.
    upload_id = str(uuid.uuid4())
    object_key = f"uploads/{upload_id}"
    url = create_presigned_upload_url(object_key, content_type, request.file_size)

    # Record the upload as pending so it can be reconciled after the client sends the PUT.
    upload = Upload(
        id=upload_id,
        original_filename=request.filename,
        content_type=content_type,
        size_bytes=request.file_size,
        object_key=object_key,
        status="pending",
    )
    try:
        with SessionLocal.begin() as session:
            session.add(upload)
    except Exception as exc:
        # Do not return a usable URL if the corresponding upload record was not saved.
        logger.exception("Could not create upload record")
        raise HTTPException(status_code=503, detail="Could not create upload record") from exc

    # Return the exact headers included in the signature, along with the URL lifetime.
    return UploadResponse(
        upload_id=upload_id,
        url=url,
        headers={"Content-Type": content_type, "Content-Length": str(request.file_size)},
        expires_in=PRESIGNED_URL_EXPIRES_SECONDS,
    )


def complete_video_upload(upload_id: str) -> UploadStatusResponse:
    # Look up the server-owned object key and expected metadata; clients cannot choose either.
    try:
        with SessionLocal() as session:
            upload = session.scalar(select(Upload).where(Upload.id == upload_id))
            if upload is None:
                raise HTTPException(status_code=404, detail="Upload not found")
            if upload.status == "uploaded":
                return UploadStatusResponse(
                    upload_id=upload.id,
                    status=upload.status,
                    uploaded_at=upload.uploaded_at.isoformat() if upload.uploaded_at else None,
                )
            if upload.status == "failed":
                raise HTTPException(status_code=409, detail="Failed upload cannot be completed")
            object_key = upload.object_key
            expected_size = upload.size_bytes
            expected_type = upload.content_type

        # Only mark uploaded after Garage confirms the object and its declared metadata.
        client = storage_client()
        metadata = client.head_object(Bucket=os.environ["S3_BUCKET"], Key=object_key)
        if metadata.get("ContentLength") != expected_size:
            raise HTTPException(status_code=409, detail="Uploaded file size does not match")
        if metadata.get("ContentType", "").lower() != expected_type:
            raise HTTPException(status_code=409, detail="Uploaded content type does not match")
    except HTTPException:
        raise
    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code")
        if error_code in {"404", "NoSuchKey", "NotFound"}:
            raise HTTPException(
                status_code=409, detail="Uploaded object was not found in storage"
            ) from exc
        raise HTTPException(status_code=503, detail="Could not verify uploaded object") from exc
    except BotoCoreError as exc:
        raise HTTPException(status_code=503, detail="Could not verify uploaded object") from exc

    uploaded_at = datetime.now(timezone.utc)
    try:
        with SessionLocal.begin() as session:
            upload = session.scalar(select(Upload).where(Upload.id == upload_id).with_for_update())
            if upload is None:
                raise HTTPException(status_code=404, detail="Upload not found")
            if upload.status == "failed":
                raise HTTPException(status_code=409, detail="Failed upload cannot be completed")
            if upload.status == "pending":
                upload.status = "uploaded"
                upload.uploaded_at = uploaded_at
                session.add(
                    UploadOutboxEvent(
                        id=str(uuid.uuid4()),
                        upload_id=upload.id,
                        event_type="upload.completed",
                        payload=json.dumps({"upload_id": upload.id}),
                    )
                )
            if upload.status != "uploaded":
                raise HTTPException(status_code=409, detail="Upload cannot be completed")
            uploaded_at = upload.uploaded_at or uploaded_at
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Could not update upload status") from exc

    return UploadStatusResponse(
        upload_id=upload_id,
        status="uploaded",
        uploaded_at=uploaded_at.isoformat(),
    )
