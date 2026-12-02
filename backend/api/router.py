from fastapi import APIRouter

from backend.api.schema import UploadRequest, UploadResponse, UploadStatusResponse
from backend.services.video_upload.upload import complete_video_upload, request_video_upload

router = APIRouter()


@router.post("/uploads", response_model=UploadResponse, status_code=201)
def create_upload(request: UploadRequest) -> UploadResponse:
    return request_video_upload(request)


@router.post("/uploads/{upload_id}/complete", response_model=UploadStatusResponse)
def complete_upload(upload_id: str) -> UploadStatusResponse:
    return complete_video_upload(upload_id)
