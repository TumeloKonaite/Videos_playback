"""Persistence operations for pending upload outbox events."""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterator

from sqlalchemy import select

from backend.repository.database import SessionLocal
from backend.repository.models import UploadOutboxEvent


@dataclass(frozen=True)
class PendingOutboxEvent:
    id: str
    upload_id: str
    event_type: str
    payload: str


class OutboxRepository:
    """Read pending events and persist their successful delivery state."""

    def __init__(self, session_factory=SessionLocal):
        self.session_factory = session_factory

    @contextmanager
    def next_pending(self) -> Iterator[PendingOutboxEvent | None]:
        """Lock one pending event until delivery succeeds or the context fails.

        The row lock prevents concurrent publishers from sending the same pending
        row. Raising from the context rolls back, leaving it pending for retry.
        """
        with self.session_factory() as session:
            with session.begin():
                event = session.scalar(
                    select(UploadOutboxEvent)
                    .where(UploadOutboxEvent.sent_at.is_(None))
                    .order_by(UploadOutboxEvent.created_at)
                    .with_for_update(skip_locked=True)
                    .limit(1)
                )
                if event is None:
                    yield None
                    return

                pending = PendingOutboxEvent(
                    id=event.id,
                    upload_id=event.upload_id,
                    event_type=event.event_type,
                    payload=event.payload,
                )
                yield pending
                event.sent_at = datetime.now(timezone.utc)
