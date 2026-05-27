import asyncio
import logging

from faststream.rabbit import RabbitBroker, RabbitQueue

from app.core.config import settings
from app.core.context import reset_correlation_id, set_correlation_id
from app.core.logging import setup_logging
from app.db.session import async_session_maker
from app.repositories.outbox import OutboxRepository


setup_logging(settings.log_level)

logger = logging.getLogger(__name__)


async def publish_outbox_batch(broker: RabbitBroker) -> int:
    async with async_session_maker() as session:
        repo = OutboxRepository(session)

        async with session.begin():
            events = await repo.get_pending_batch(settings.outbox_batch_size)

            if not events:
                return 0

            logger.info(
                "outbox batch loaded size=%s",
                len(events),
            )

            for event in events:
                correlation_id = str(event.payload.get("correlation_id", "-"))
                token = set_correlation_id(correlation_id)

                try:
                    logger.info(
                        "outbox publishing started event_id=%s aggregate_id=%s attempts=%s",
                        event.id,
                        event.aggregate_id,
                        event.attempts,
                    )

                    await broker.publish(
                        event.payload,
                        queue=settings.payments_new_queue,
                        persist=True,
                        headers={
                            "x-correlation-id": correlation_id,
                            "x-outbox-event-id": str(event.id),
                        },
                    )

                    await repo.mark_published(event)

                    logger.info(
                        "outbox publishing finished event_id=%s aggregate_id=%s",
                        event.id,
                        event.aggregate_id,
                    )

                except Exception as exc:
                    logger.exception(
                        "outbox publish failed event_id=%s aggregate_id=%s",
                        event.id,
                        event.aggregate_id,
                    )

                    await repo.mark_publish_failed(event, exc)

                finally:
                    reset_correlation_id(token)

        return len(events)


async def run() -> None:
    logger.info("outbox worker starting")

    async with RabbitBroker(settings.rabbitmq_url) as broker:
        await broker.declare_queue(
            RabbitQueue(
                settings.payments_new_queue,
                durable=True,
            ),
        )

        await broker.declare_queue(
            RabbitQueue(
                settings.payments_dlq_queue,
                durable=True,
            ),
        )

        logger.info(
            "outbox worker started payments_queue=%s dlq_queue=%s",
            settings.payments_new_queue,
            settings.payments_dlq_queue,
        )

        while True:
            processed = await publish_outbox_batch(broker)

            if processed == 0:
                await asyncio.sleep(settings.outbox_poll_interval_seconds)


if __name__ == "__main__":
    asyncio.run(run())