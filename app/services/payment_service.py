import logging
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import PaymentStatus
from app.models.outbox import OutboxEvent
from app.models.payment import Payment
from app.repositories.outbox import OutboxRepository
from app.repositories.payments import PaymentRepository
from app.schemas.payments import PaymentCreateRequest


logger = logging.getLogger(__name__)


class PaymentService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._payments = PaymentRepository(session)
        self._outbox = OutboxRepository(session)

    async def create_payment(
        self,
        payload: PaymentCreateRequest,
        idempotency_key: str,
        correlation_id: str,
    ) -> Payment:
        logger.info(
            "payment service create started idempotency_key=%s correlation_id=%s",
            idempotency_key,
            correlation_id,
        )

        existing_payment = await self._payments.get_by_idempotency_key(
            idempotency_key,
        )

        if existing_payment is not None:
            logger.info(
                "idempotency hit payment_id=%s status=%s idempotency_key=%s",
                existing_payment.id,
                existing_payment.status.value,
                idempotency_key,
            )
            return existing_payment

        payment_id = uuid.uuid4()
        event_id = uuid.uuid4()

        payment = Payment(
            id=payment_id,
            amount=payload.amount,
            currency=payload.currency,
            description=payload.description,
            metadata_=payload.metadata,
            status=PaymentStatus.PENDING,
            idempotency_key=idempotency_key,
            webhook_url=str(payload.webhook_url),
        )

        outbox_event = OutboxEvent(
            id=event_id,
            event_type="payment.created",
            aggregate_type="payment",
            aggregate_id=payment_id,
            payload={
                "event_id": str(event_id),
                "payment_id": str(payment_id),
                "attempt": 0,
                "correlation_id": correlation_id,
                "idempotency_key": idempotency_key,
            },
        )

        self._payments.add(payment)
        self._outbox.add(outbox_event)

        logger.info(
            "payment and outbox event prepared payment_id=%s event_id=%s",
            payment_id,
            event_id,
        )

        try:
            await self._session.flush()

        except IntegrityError:
            logger.warning(
                "payment insert integrity error, trying to load duplicated payment idempotency_key=%s",
                idempotency_key,
            )

            await self._session.rollback()

            duplicated = await self._payments.get_by_idempotency_key(
                idempotency_key,
            )

            if duplicated is None:
                logger.exception(
                    "payment insert failed and duplicated payment was not found idempotency_key=%s",
                    idempotency_key,
                )
                raise

            logger.info(
                "duplicated payment loaded payment_id=%s idempotency_key=%s",
                duplicated.id,
                idempotency_key,
            )

            return duplicated

        logger.info(
            "payment service create finished payment_id=%s event_id=%s",
            payment_id,
            event_id,
        )

        return payment