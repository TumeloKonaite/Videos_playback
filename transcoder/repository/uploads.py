from contextlib import contextmanager

from sqlalchemy import select, update
from sqlalchemy import text

from transcoder.repository.database import SessionLocal
from transcoder.repository.models import Upload


class UploadRepository:
    """Database operations for source uploads and their HLS processing state."""

    def __init__(self, session_factory=SessionLocal):
        self.session_factory = session_factory

    @contextmanager
    def lock_upload(self, upload_id: str):
        """Serialize processing attempts for one upload across service instances."""
        connection = self.session_factory.kw["bind"].connect()
        try:
            connection.execute(
                text("SELECT pg_advisory_lock(hashtext(:upload_id))"),
                {"upload_id": upload_id},
            )
            connection.commit()
            yield
        finally:
            try:
                connection.execute(
                    text("SELECT pg_advisory_unlock(hashtext(:upload_id))"),
                    {"upload_id": upload_id},
                )
                connection.commit()
            finally:
                connection.close()

    def get_uploaded_source(self, upload_id: str) -> tuple[str, str]:
        """Return source object key and filename, requiring a completed upload."""
        with self.session_factory() as session:
            upload = session.scalar(select(Upload).where(Upload.id == upload_id))
            if upload is None:
                raise LookupError(f"Upload {upload_id} was not found")
            if upload.status != "uploaded":
                raise ValueError(
                    f"Upload {upload_id} is not uploaded (status={upload.status})"
                )
            return upload.object_key, upload.original_filename

    def get_published_result(self, upload_id: str) -> dict | None:
        """Return the prior successful result so duplicate messages are harmless."""
        with self.session_factory() as session:
            upload = session.scalar(select(Upload).where(Upload.id == upload_id))
            if upload is None or upload.processing_status != "published":
                return None
            return {
                "upload_id": upload.id,
                "status": "published",
                "bucket": upload.hls_bucket,
                "prefix": upload.hls_prefix,
                "master_key": upload.hls_master_key,
            }

    def mark_processing(self, upload_id: str) -> None:
        with self.session_factory.begin() as session:
            session.execute(
                update(Upload).where(Upload.id == upload_id).values(
                    processing_status="processing", hls_bucket=None, hls_prefix=None,
                    hls_master_key=None, processing_error=None,
                )
            )

    def mark_published(
        self, upload_id: str, *, bucket: str, prefix: str, master_key: str
    ) -> None:
        with self.session_factory.begin() as session:
            session.execute(
                update(Upload).where(Upload.id == upload_id).values(
                    processing_status="published", hls_bucket=bucket,
                    hls_prefix=prefix, hls_master_key=master_key,
                    processing_error=None,
                )
            )

    def mark_failed(self, upload_id: str, message: str) -> None:
        with self.session_factory.begin() as session:
            session.execute(
                update(Upload).where(Upload.id == upload_id).values(
                    processing_status="failed", hls_bucket=None, hls_prefix=None,
                    hls_master_key=None, processing_error=message[-2000:],
                )
            )
