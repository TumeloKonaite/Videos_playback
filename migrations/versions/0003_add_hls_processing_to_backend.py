"""Expose transcoder processing state to the playback API."""

from alembic import op
import sqlalchemy as sa

revision = "0003_hls_backend"
down_revision = "0002_create_upload_outbox"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The transcoder has an independent Alembic chain that may have created these
    # shared-table columns first (or may do so concurrently during Compose startup).
    # Use atomic PostgreSQL IF NOT EXISTS because the transcoder has its own
    # migration chain for these shared-table columns and both services may start
    # at the same time in Compose.
    op.execute("ALTER TABLE video_uploads ADD COLUMN IF NOT EXISTS processing_status VARCHAR(20) NOT NULL DEFAULT 'not_started'")
    op.execute("ALTER TABLE video_uploads ADD COLUMN IF NOT EXISTS hls_bucket VARCHAR(255)")
    op.execute("ALTER TABLE video_uploads ADD COLUMN IF NOT EXISTS hls_prefix VARCHAR(512)")
    op.execute("ALTER TABLE video_uploads ADD COLUMN IF NOT EXISTS hls_master_key VARCHAR(512)")
    op.execute("""
        DO $$ BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'ck_video_uploads_processing_status'
            ) THEN
                ALTER TABLE video_uploads ADD CONSTRAINT ck_video_uploads_processing_status
                CHECK (processing_status IN ('not_started', 'processing', 'published', 'failed'));
            END IF;
        END $$
    """)
    op.execute("ALTER TABLE video_uploads ALTER COLUMN processing_status DROP DEFAULT")


def downgrade() -> None:
    # These columns are owned by the transcoder migration chain; do not remove
    # them when downgrading the backend migration chain.
    pass
