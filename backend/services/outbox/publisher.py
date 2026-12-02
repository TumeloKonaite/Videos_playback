"""Publish committed upload events from PostgreSQL to RabbitMQ."""

import json
import os
import time
from datetime import datetime, timezone

import pika
from sqlalchemy import select

from backend.repository.database import SessionLocal
from backend.repository.models import UploadOutboxEvent


def publish_once() -> int:
    """Publish one pending event, returning 0 when the queue is empty."""
    with SessionLocal() as session:
        event = session.scalar(
            select(UploadOutboxEvent)
            .where(UploadOutboxEvent.sent_at.is_(None))
            .order_by(UploadOutboxEvent.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if event is None:
            session.rollback()
            return 0

        # Hold the row lock across delivery. A crash after publish but before commit
        # can redeliver; the stable message_id/upload_id lets consumers deduplicate.
        try:
            params = pika.URLParameters(os.environ["RABBITMQ_URL"])
            connection = pika.BlockingConnection(params)
            try:
                channel = connection.channel()
                queue = os.getenv("RABBITMQ_QUEUE", "video.uploads")
                channel.queue_declare(queue=queue, durable=True)
                channel.confirm_delivery()
                channel.basic_publish(
                    exchange="",
                    routing_key=queue,
                    body=event.payload.encode("utf-8"),
                    properties=pika.BasicProperties(
                        content_type="application/json",
                        delivery_mode=2,
                        message_id=event.id,
                        type=event.event_type,
                        headers={"upload_id": event.upload_id},
                    ),
                    mandatory=True,
                )
            finally:
                connection.close()

            event.sent_at = datetime.now(timezone.utc)
            session.commit()
            return 1
        except Exception:
            session.rollback()
            raise


def main() -> None:
    retry_seconds = float(os.getenv("OUTBOX_RETRY_SECONDS", "5"))
    idle_seconds = float(os.getenv("OUTBOX_POLL_SECONDS", "1"))
    while True:
        try:
            published = publish_once()
            if not published:
                time.sleep(idle_seconds)
        except Exception as exc:
            # Keep the event pending and retry. Avoid a tight failure loop.
            print(f"Outbox publish failed: {exc}", flush=True)
            time.sleep(retry_seconds)


if __name__ == "__main__":
    main()
