"""Add independent transcoding state to existing upload metadata."""

from alembic import op
import sqlalchemy as sa

revision = "t0001_hls_processing"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("video_uploads", sa.Column("processing_status", sa.String(20), nullable=False, server_default="not_started"))
    op.add_column("video_uploads", sa.Column("hls_bucket", sa.String(255), nullable=True))
    op.add_column("video_uploads", sa.Column("hls_prefix", sa.String(512), nullable=True))
    op.add_column("video_uploads", sa.Column("hls_master_key", sa.String(512), nullable=True))
    op.add_column("video_uploads", sa.Column("processing_error", sa.String(2000), nullable=True))
    op.create_check_constraint(
        "ck_video_uploads_processing_status", "video_uploads",
        "processing_status IN ('not_started', 'processing', 'published', 'failed')",
    )
    op.alter_column("video_uploads", "processing_status", server_default=None)


def downgrade() -> None:
    op.drop_constraint("ck_video_uploads_processing_status", "video_uploads", type_="check")
    for name in ("processing_error", "hls_master_key", "hls_prefix", "hls_bucket", "processing_status"):
        op.drop_column("video_uploads", name)
