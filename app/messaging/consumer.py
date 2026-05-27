import asyncio
import logging
from datetime import datetime, timezone

from faststream import FastStream

from app.core.config import settings
from app.core.context import reset_correlation_id, set_correlation_id
from app.db.session import async_session_maker
from app.messaging.broker import broker, payments_dlq_queue, payments_new_queue
from app.schemas.events import PaymentCreatedEvent, PaymentDeadLetterEvent
from app.services.payment_processor import PaymentProcessor


logger = logging.getLogger(__name__)

stream_app = FastStream(broker)


@stream_app.after_startup
async def declare_topology() -> None:
    await broker.declare_queue(payments_dlq_queue)

    logger.info(
        "consumer topology declared payments_queue=%s dlq_queue=%s",
        settings.payments_new_queue,
        settings.payments_dlq_queue,
    )


@broker.subscriber(payments_new_queue)
async def handle_payment_created(raw_event: PaymentCreatedEvent) -> None:
    token = set_correlation_id(raw_event.correlation_id)

    try:
        logger.info(
            "payment event received event_id=%s payment_id=%s attempt=%s",
            raw_event.event_id,
            raw_event.payment_id,
            raw_event.attempt,
        )

        async with async_session_maker() as session:
            processor = PaymentProcessor(session)
            await processor.process(
                payment_id=raw_event.payment_id,
                correlation_id=raw_event.correlation_id,
            )

        logger.info(
            "payment event processed event_id=%s payment_id=%s",
            raw_event.event_id,
            raw_event.payment_id,
        )

    except Exception as exc:
        logger.exception(
            "payment message processing failed event_id=%s payment_id=%s attempt=%s",
            raw_event.event_id,
            raw_event.payment_id,
            raw_event.attempt,
        )

        await retry_or_dead_letter(raw_event, exc)

    finally:
        reset_correlation_id(token)


async def retry_or_dead_letter(
    event: PaymentCreatedEvent,
    exc: Exception,
) -> None:
    next_attempt = event.attempt + 1

    if next_attempt >= settings.consumer_max_attempts:
        dead_letter = PaymentDeadLetterEvent(
            event_id=event.event_id,
            payment_id=event.payment_id,
            attempt=next_attempt,
            correlation_id=event.correlation_id,
            idempotency_key=event.idempotency_key,
            error=repr(exc),
            failed_at=datetime.now(timezone.utc),
        )

        logger.error(
            "payment message moved to dlq event_id=%s payment_id=%s attempts=%s error=%s",
            event.event_id,
            event.payment_id,
            next_attempt,
            repr(exc),
        )

        await broker.publish(
            dead_letter.model_dump(mode="json"),
            queue=settings.payments_dlq_queue,
            headers={
                "x-correlation-id": event.correlation_id,
                "x-error": repr(exc),
            },
        )

        return

    delay_seconds = min(2 ** event.attempt, 30)

    logger.warning(
        "payment message scheduled for retry event_id=%s payment_id=%s next_attempt=%s delay_seconds=%s error=%s",
        event.event_id,
        event.payment_id,
        next_attempt,
        delay_seconds,
        repr(exc),
    )

    await asyncio.sleep(delay_seconds)

    retry_event = event.model_copy(
        update={
            "attempt": next_attempt,
        },
    )

    await broker.publish(
        retry_event.model_dump(mode="json"),
        queue=settings.payments_new_queue,
        headers={
            "x-correlation-id": event.correlation_id,
            "x-retry-attempt": str(next_attempt),
        },
    )