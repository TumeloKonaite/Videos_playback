from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field


class UploadRequest(BaseModel):
    filename: Annotated[str, Field(min_length=1, max_length=255)]
    content_type: Annotated[str, Field(min_length=1, max_length=100)]
    file_size: Annotated[int, Field(gt=0)]


class UploadResponse(BaseModel):
    upload_id: str
    url: str
    headers: dict[str, str]
    expires_in: int


class UploadStatusResponse(BaseModel):
    upload_id: str
    status: str
    uploaded_at: str | None = None


class VideoListItem(BaseModel):
    upload_id: str
    filename: str
    content_type: str
    file_size: int
    status: str
    processing_status: str
    created_at: datetime
    uploaded_at: datetime | None = None


class VideoListResponse(BaseModel):
    videos: list[VideoListItem]
    total: int


class PlaybackResponse(BaseModel):
    upload_id: str
    url: str
    expires_in: int
    content_type: str = "application/vnd.apple.mpegurl"
