"""Read video upload records for discovery."""

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from backend.api.schema import VideoListItem, VideoListResponse
from backend.repository.database import SessionLocal
from backend.repository.models import Upload


def list_videos() -> VideoListResponse:
    try:
        with SessionLocal() as session:
            uploads = session.scalars(
                select(Upload).order_by(Upload.created_at.desc(), Upload.id.desc())
            ).all()
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Could not retrieve videos") from exc

    videos = [
        VideoListItem(
            upload_id=upload.id,
            filename=upload.original_filename,
            content_type=upload.content_type,
            file_size=upload.size_bytes,
            status=upload.status,
            processing_status=upload.processing_status,
            created_at=upload.created_at,
            uploaded_at=upload.uploaded_at,
        )
        for upload in uploads
    ]
    return VideoListResponse(videos=videos, total=len(videos))
