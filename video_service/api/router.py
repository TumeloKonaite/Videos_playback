from fastapi import APIRouter

from backend.api.schema import (
    PlaybackResponse,
    UploadRequest,
    UploadResponse,
    UploadStatusResponse,
    VideoListResponse,
)
from backend.services.video_upload.discovery import list_videos
from backend.services.playback.playback import create_playback_url
from backend.services.video_upload.upload import complete_video_upload, request_video_upload

router = APIRouter()


@router.post("/uploads", response_model=UploadResponse, status_code=201)
def create_upload(request: UploadRequest) -> UploadResponse:
    return request_video_upload(request)


@router.post("/uploads/{upload_id}/complete", response_model=UploadStatusResponse)
def complete_upload(upload_id: str) -> UploadStatusResponse:
    return complete_video_upload(upload_id)


@router.get("/videos", response_model=VideoListResponse)
def discover_videos() -> VideoListResponse:
    return list_videos()


@router.get("/videos/{upload_id}/playback", response_model=PlaybackResponse)
def get_playback(upload_id: str) -> PlaybackResponse:
    return create_playback_url(upload_id)
