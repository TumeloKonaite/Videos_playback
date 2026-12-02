from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Upload(Base):
    __tablename__ = "video_uploads"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'uploaded', 'failed')", name="ck_video_uploads_status"),
        CheckConstraint(
            "processing_status IN ('not_started', 'processing', 'published', 'failed')",
            name="ck_video_uploads_processing_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(20), nullable=False, default="not_started")
    hls_bucket: Mapped[str | None] = mapped_column(String(255), nullable=True)
    hls_prefix: Mapped[str | None] = mapped_column(String(512), nullable=True)
    hls_master_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    processing_error: Mapped[str | None] = mapped_column(String(2000), nullable=True)
