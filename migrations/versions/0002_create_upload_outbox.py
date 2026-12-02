"""Create the transactional upload event outbox."""

from alembic import op
import sqlalchemy as sa

revision = "0002_create_upload_outbox"
down_revision = "0001_create_video_uploads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "upload_outbox",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("upload_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("event_type = 'upload.completed'", name="ck_upload_outbox_event_type"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("upload_id", name="uq_upload_outbox_upload_id"),
    )
    op.create_index("ix_upload_outbox_upload_id", "upload_outbox", ["upload_id"])
    op.create_index("ix_upload_outbox_pending", "upload_outbox", ["created_at"], postgresql_where=sa.text("sent_at IS NULL"))


def downgrade() -> None:
    op.drop_index("ix_upload_outbox_pending", table_name="upload_outbox")
    op.drop_index("ix_upload_outbox_upload_id", table_name="upload_outbox")
    op.drop_table("upload_outbox")
