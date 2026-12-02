import os
import subprocess
import tempfile
import uuid
from pathlib import Path

from transcoder.repository import UploadRepository
from transcoder.storage import storage_client


def _required(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if not value:
        raise RuntimeError(f"{name} is required")
    return value


def _renditions():
    # label,width,height,video kbps,audio kbps,fps
    return [
        ("480p", 854, 480, 1200, 128, 30),
        ("720p", 1280, 720, 2500, 128, 30),
        ("1080p", 1920, 1080, 5000, 192, 30),
    ]


def _transcode(source: Path, root: Path, item, segment_seconds: int) -> None:
    label, width, height, v_kbps, a_kbps, fps = item
    directory = root / label
    directory.mkdir(parents=True, exist_ok=True)
    gop = fps * segment_seconds
    scale = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"
    )
    command = [
        _required("FFMPEG_BINARY", "ffmpeg"), "-nostdin", "-y", "-i", str(source),
        "-vf", scale, "-r", str(fps), "-g", str(gop), "-keyint_min", str(gop),
        "-sc_threshold", "0", "-force_key_frames", f"expr:gte(t,n_forced*{segment_seconds})",
        "-c:v", "libx264", "-preset", os.getenv("FFMPEG_PRESET", "fast"),
        "-b:v", f"{v_kbps}k", "-maxrate", f"{int(v_kbps * 1.07)}k",
        "-bufsize", f"{v_kbps * 2}k", "-c:a", "aac", "-b:a", f"{a_kbps}k", "-ar", "48000",
        "-hls_time", str(segment_seconds), "-hls_playlist_type", "vod",
        "-hls_segment_filename", str(directory / "seg_%05d.ts"), str(directory / "index.m3u8"),
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        details = (exc.stderr or exc.stdout or "ffmpeg failed")[-4000:]
        raise RuntimeError(f"ffmpeg failed for {label}: {details}") from exc
    playlist = directory / "index.m3u8"
    if not playlist.is_file() or not list(directory.glob("*.ts")):
        raise RuntimeError(f"ffmpeg produced no complete HLS output for {label}")


def _master(root: Path) -> Path:
    lines = ["#EXTM3U", "#EXT-X-VERSION:3"]
    for label, width, height, video, audio, _fps in _renditions():
        lines.extend((
            f"#EXT-X-STREAM-INF:BANDWIDTH={(video + audio) * 1000},RESOLUTION={width}x{height}",
            f"{label}/index.m3u8",
        ))
    path = root / "master.m3u8"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _rewrite_playlists(root: Path, attempt_prefix: str) -> None:
    # The stable master lives at hls/<id>/master.m3u8, so point its variant
    # playlists to hls/<id>/attempts/<attempt>/... relative to that location.
    # Rendition playlists remain alongside their segments and keep local URIs.
    master = root / "master.m3u8"
    attempt_relative = attempt_prefix.split("/", 2)[2]
    lines = master.read_text(encoding="utf-8").splitlines()
    rewritten = [
        f"{attempt_relative}/{line}" if line and not line.startswith("#") else line
        for line in lines
    ]
    master.write_text("\n".join(rewritten) + "\n", encoding="utf-8")


def _put_tree(client, root: Path, bucket: str, prefix: str) -> list[str]:
    keys = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        key = f"{prefix}/{path.relative_to(root).as_posix()}"
        content_type = "application/vnd.apple.mpegurl" if path.suffix == ".m3u8" else "video/mp2t"
        client.upload_file(str(path), bucket, key, ExtraArgs={"ContentType": content_type})
        keys.append(key)
    if not keys:
        raise RuntimeError("No HLS assets were generated")
    return keys


def _delete_prefix(client, bucket: str, prefix: str) -> None:
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix.rstrip("/") + "/"):
        objects = [{"Key": item["Key"]} for item in page.get("Contents", [])]
        if objects:
            client.delete_objects(Bucket=bucket, Delete={"Objects": objects, "Quiet": True})


def process_upload(upload_id: str) -> dict:
    repository = UploadRepository()
    with repository.lock_upload(upload_id):
        published_result = repository.get_published_result(upload_id)
        if published_result is not None:
            return published_result
        source_key, original_filename = repository.get_uploaded_source(upload_id)
        source_bucket = _required("SOURCE_BUCKET", os.getenv("S3_BUCKET"))
        output_bucket = _required("OUTPUT_BUCKET", source_bucket)
        output_prefix = f"hls/{upload_id}"
        attempt_prefix = f"{output_prefix}/attempts/{uuid.uuid4().hex}"
        repository.mark_processing(upload_id)

        client = storage_client()
        stable_master_key = f"{output_prefix}/master.m3u8"
        try:
            segment_seconds = int(os.getenv("HLS_SEGMENT_SECONDS", "4"))
            if segment_seconds <= 0:
                raise ValueError("HLS_SEGMENT_SECONDS must be greater than zero")
            with tempfile.TemporaryDirectory(prefix="beautyvids-transcode-") as temporary:
                work = Path(temporary)
                source = work / (Path(original_filename).suffix or ".video")
                client.download_file(source_bucket, source_key, str(source))
                root = work / "hls"
                for rendition in _renditions():
                    _transcode(source, root, rendition, segment_seconds)
                _master(root)
                _rewrite_playlists(root, attempt_prefix)
                _put_tree(client, root, output_bucket, attempt_prefix)
                # Publish stable pointer only after all immutable attempt assets exist.
                client.copy_object(
                    Bucket=output_bucket,
                    Key=stable_master_key,
                    CopySource={"Bucket": output_bucket, "Key": f"{attempt_prefix}/master.m3u8"},
                    ContentType="application/vnd.apple.mpegurl",
                    MetadataDirective="REPLACE",
                )

            try:
                repository.mark_published(
                    upload_id, bucket=output_bucket, prefix=output_prefix,
                    master_key=stable_master_key,
                )
            except Exception:
                # A database failure after object publication must not leave a playable pointer.
                client.delete_object(Bucket=output_bucket, Key=stable_master_key)
                raise

            return {
                "upload_id": upload_id, "status": "published", "bucket": output_bucket,
                "prefix": output_prefix, "master_key": stable_master_key,
            }
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            try:
                # Hide any old or partially published stable manifest on all failed runs.
                client.delete_object(Bucket=output_bucket, Key=stable_master_key)
            except Exception:
                error += "; additionally failed to remove published master playlist"
            try:
                repository.mark_failed(upload_id, error)
            except Exception as db_exc:
                raise RuntimeError(
                    f"{error}; also failed to record database failure: {db_exc}"
                ) from exc
            raise RuntimeError(error) from exc
