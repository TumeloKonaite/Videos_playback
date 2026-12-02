"""Consume upload completion events and hand them to the HLS processor."""

import json
import logging
import os
import time

import pika

from transcoder.services.hls.transcode import process_upload

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


def _consume(connection: pika.BlockingConnection) -> None:
    channel = connection.channel()
    queue = os.getenv("RABBITMQ_QUEUE", "video.uploads")
    channel.queue_declare(queue=queue, durable=True)
    channel.basic_qos(prefetch_count=1)

    def on_message(ch, method, properties, body: bytes) -> None:
        try:
            event = json.loads(body)
            upload_id = event.get("upload_id")
            if not isinstance(upload_id, str) or not upload_id:
                raise ValueError("upload.completed event is missing upload_id")
            logger.info(
                "Processing upload event_id=%s upload_id=%s",
                properties.message_id,
                upload_id,
            )
            result = process_upload(upload_id)
            ch.basic_ack(delivery_tag=method.delivery_tag)
            logger.info("Upload processing complete: %s", result)
        except Exception:
            logger.exception(
                "Upload processing failed event_id=%s; returning message to queue",
                properties.message_id,
            )
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
            time.sleep(float(os.getenv("RABBITMQ_RETRY_SECONDS", "5")))

    channel.basic_consume(queue=queue, on_message_callback=on_message, auto_ack=False)
    logger.info("Consuming RabbitMQ queue %s", queue)
    channel.start_consuming()


def main() -> None:
    retry_seconds = float(os.getenv("RABBITMQ_RETRY_SECONDS", "5"))
    while True:
        try:
            url = os.environ["RABBITMQ_URL"]
            parameters = pika.URLParameters(url)
            # Processing is synchronous and can run longer than RabbitMQ's default
            # heartbeat interval; disabling heartbeats keeps the unacked delivery
            # owned by this worker until FFmpeg finishes.
            parameters.heartbeat = 0
            connection = pika.BlockingConnection(parameters)
            try:
                _consume(connection)
            finally:
                if connection.is_open:
                    connection.close()
        except KeyboardInterrupt:
            logger.info("Transcoder worker stopped")
            return
        except Exception:
            logger.exception("RabbitMQ consumer disconnected; reconnecting in %s seconds", retry_seconds)
            time.sleep(retry_seconds)


if __name__ == "__main__":
    main()
