"""Build a short-lived, fully signed HLS playlist for private Garage objects."""

import posixpath
from urllib.parse import urlsplit

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException
from sqlalchemy import select

from backend.api.schema import PlaybackResponse
from backend.repository.database import SessionLocal
from backend.repository.models import Upload
from backend.settings import PLAYBACK_URL_EXPIRES_SECONDS
from backend.storage.client import storage_client


def _playlist_key(upload: Upload) -> tuple[str, str]:
    if upload.status != "uploaded":
        raise HTTPException(status_code=409, detail="Video upload is not complete")
    if upload.processing_status == "processing":
        raise HTTPException(status_code=409, detail="HLS processing is still in progress")
    if upload.processing_status == "failed":
        raise HTTPException(status_code=409, detail="HLS processing failed")
    if upload.processing_status != "published" or not upload.hls_bucket or not upload.hls_master_key:
        raise HTTPException(status_code=409, detail="Video is not ready for playback")
    return upload.hls_bucket, upload.hls_master_key


def _signed_playlist(client, signer, bucket: str, key: str, upload_id: str) -> str:
    try:
        response = client.get_object(Bucket=bucket, Key=key)
        raw = response["Body"].read().decode("utf-8")
    except (BotoCoreError, ClientError, KeyError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=503, detail="Could not load HLS playlist") from exc

    base = posixpath.dirname(key)
    result: list[str] = []
    for line in raw.splitlines():
        value = line.strip()
        if not value or value.startswith("#"):
            result.append(line)
            continue
        # HLS URI lines can be relative paths or absolute URLs. Only allow references
        # that resolve within this upload's HLS prefix; never sign arbitrary keys.
        parsed = urlsplit(value)
        if parsed.scheme or parsed.netloc or value.startswith("/"):
            raise HTTPException(status_code=502, detail="HLS playlist contains an unsupported URI")
        child = posixpath.normpath(posixpath.join(base, parsed.path))
        prefix = f"hls/{upload_id}/"
        if not child.startswith(prefix) or child == prefix.rstrip("/"):
            raise HTTPException(status_code=502, detail="HLS playlist references an invalid object")
        if parsed.path.lower().endswith(".m3u8"):
            child_playlist = _signed_playlist(client, signer, bucket, child, upload_id)
            child = f"hls/{upload_id}/playback/{__import__('uuid').uuid4().hex}.m3u8"
            client.put_object(
                Bucket=bucket,
                Key=child,
                Body=child_playlist.encode("utf-8"),
                ContentType="application/vnd.apple.mpegurl",
            )
        url = signer.generate_presigned_url(
            "get_object", Params={"Bucket": bucket, "Key": child},
            ExpiresIn=PLAYBACK_URL_EXPIRES_SECONDS,
        )
        result.append(url + (f"&{parsed.query}" if parsed.query else ""))
    return "\n".join(result) + "\n"


def create_playback_url(upload_id: str) -> PlaybackResponse:
    try:
        with SessionLocal() as session:
            upload = session.scalar(select(Upload).where(Upload.id == upload_id))
            if upload is None:
                raise HTTPException(status_code=404, detail="Video not found")
            bucket, master_key = _playlist_key(upload)
        # The master playlist is fetched and rewritten by the API; all referenced
        # rendition playlists and media segments are fetched directly from Garage.
        client = storage_client()
        signer = storage_client(public=True)
        playlist = _signed_playlist(client, signer, bucket, master_key, upload_id)
        # An encoded data URL would exceed practical URL limits. Instead publish a
        # temporary, signed master object containing the rewritten manifest.
        # Garage's S3 API supports object writes, so use a random per-request key.
        import uuid

        playback_key = f"hls/{upload_id}/playback/{uuid.uuid4().hex}.m3u8"
        client.put_object(
            Bucket=bucket,
            Key=playback_key,
            Body=playlist.encode("utf-8"),
            ContentType="application/vnd.apple.mpegurl",
            Metadata={"expires-after": str(PLAYBACK_URL_EXPIRES_SECONDS)},
        )
        url = signer.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": playback_key},
            ExpiresIn=PLAYBACK_URL_EXPIRES_SECONDS,
        )
        return PlaybackResponse(
            upload_id=upload_id, url=url, expires_in=PLAYBACK_URL_EXPIRES_SECONDS
        )
    except HTTPException:
        raise
    except (BotoCoreError, ClientError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Playback storage is unavailable") from exc
