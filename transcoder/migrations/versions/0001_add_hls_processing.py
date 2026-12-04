"""Add independent transcoding state to existing upload metadata."""

from alembic import op

revision = "t0001_hls_processing"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The backend migration chain also adds the public processing columns to
    # this shared table. Make this independent chain safe whichever service
    # reaches the table first.
    op.execute(
        "ALTER TABLE video_uploads "
        "ADD COLUMN IF NOT EXISTS processing_status VARCHAR(20) "
        "NOT NULL DEFAULT 'not_started'"
    )
    op.execute("ALTER TABLE video_uploads ADD COLUMN IF NOT EXISTS hls_bucket VARCHAR(255)")
    op.execute("ALTER TABLE video_uploads ADD COLUMN IF NOT EXISTS hls_prefix VARCHAR(512)")
    op.execute("ALTER TABLE video_uploads ADD COLUMN IF NOT EXISTS hls_master_key VARCHAR(512)")
    op.execute("ALTER TABLE video_uploads ADD COLUMN IF NOT EXISTS processing_error VARCHAR(2000)")
    op.execute(
        """DO $$ BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = 'ck_video_uploads_processing_status'
            ) THEN
                ALTER TABLE video_uploads ADD CONSTRAINT ck_video_uploads_processing_status
                CHECK (processing_status IN ('not_started', 'processing', 'published', 'failed'));
            END IF;
        END $$"""
    )
    op.alter_column("video_uploads", "processing_status", server_default=None)


def downgrade() -> None:
    op.drop_constraint("ck_video_uploads_processing_status", "video_uploads", type_="check")
    for name in ("processing_error", "hls_master_key", "hls_prefix", "hls_bucket", "processing_status"):
        op.drop_column("video_uploads", name)
