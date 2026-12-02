"""Publish pending upload events from PostgreSQL to RabbitMQ."""

import os
import time

import pika

from backend.repository.outbox import OutboxRepository, PendingOutboxEvent


class OutboxPublisher:
    """Coordinate outbox reads with confirmed delivery to RabbitMQ."""

    def __init__(self, repository: OutboxRepository | None = None):
        self.repository = repository or OutboxRepository()

    def publish_once(self) -> int:
        """Publish one pending event, returning 0 when the queue is empty."""
        with self.repository.next_pending() as event:
            if event is None:
                return 0
            self._publish(event)
            # The repository marks sent and commits only when this context exits
            # normally. Any broker error leaves the event pending for retry.
            return 1

    @staticmethod
    def _publish(event: PendingOutboxEvent) -> None:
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


def main() -> None:
    publisher = OutboxPublisher()
    retry_seconds = float(os.getenv("OUTBOX_RETRY_SECONDS", "5"))
    idle_seconds = float(os.getenv("OUTBOX_POLL_SECONDS", "1"))
    while True:
        try:
            published = publisher.publish_once()
            if not published:
                time.sleep(idle_seconds)
        except Exception as exc:
            # Repository rolls back on failure, so the event remains pending.
            print(f"Outbox publish failed: {exc}", flush=True)
            time.sleep(retry_seconds)


if __name__ == "__main__":
    main()
