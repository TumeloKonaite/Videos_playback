import os


def env_int(name: str, default: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer") from exc
    if value <= 0:
        raise RuntimeError(f"{name} must be greater than zero")
    return value


MAX_UPLOAD_SIZE_BYTES = env_int("MAX_UPLOAD_SIZE_BYTES", 500 * 1024 * 1024)
PRESIGNED_URL_EXPIRES_SECONDS = env_int("PRESIGNED_URL_EXPIRES_SECONDS", 300)
PLAYBACK_URL_EXPIRES_SECONDS = env_int("PLAYBACK_URL_EXPIRES_SECONDS", 300)
ALLOWED_CONTENT_TYPES = {
    item.strip().lower()
    for item in os.getenv(
        "ALLOWED_VIDEO_CONTENT_TYPES", "video/mp4,video/quicktime,video/webm"
    ).split(",")
    if item.strip()
}
FRONTEND_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8081,http://127.0.0.1:8081",
    ).split(",")
    if origin.strip()
]
