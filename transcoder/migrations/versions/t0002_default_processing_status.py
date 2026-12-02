"""Give new uploads a database default processing state."""

from alembic import op
import sqlalchemy as sa

revision = "t0002_default_processing_status"
down_revision = "t0001_hls_processing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Upload rows are created by the backend, which should not need to know the
    # transcoder's internal state columns. Keep this default at the DB level.
    op.alter_column(
        "video_uploads",
        "processing_status",
        existing_type=sa.String(length=20),
        server_default="not_started",
    )


def downgrade() -> None:
    op.alter_column(
        "video_uploads",
        "processing_status",
        existing_type=sa.String(length=20),
        server_default=None,
    )
