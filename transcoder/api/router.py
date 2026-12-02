from fastapi import APIRouter, HTTPException

from transcoder.api.schema import ProcessResponse
from transcoder.services.hls.transcode import process_upload

router = APIRouter()


@router.post(
    "/process/{upload_id}",
    response_model=ProcessResponse,
    description="Transcode an uploaded video to HLS and return its master playlist location.",
)
def process(upload_id: str):
    try:
        return process_upload(upload_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
