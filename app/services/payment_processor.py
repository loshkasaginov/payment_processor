import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import PaymentStatus
from app.repositories.payments import PaymentRepository
from app.services.gateway import PaymentGatewayEmulator
from app.services.webhook import WebhookClient


logger = logging.getLogger(__name__)


class PaymentProcessor:
    def __init__(
        self,
        session: AsyncSession,
        gateway: PaymentGatewayEmulator | None = None,
        webhook_client: WebhookClient | None = None,
    ) -> None:
        self._session = session
        self._payments = PaymentRepository(session)
        self._gateway = gateway or PaymentGatewayEmulator()
        self._webhook_client = webhook_client or WebhookClient()

    async def process(
        self,
        payment_id: uuid.UUID,
        correlation_id: str,
    ) -> None:
        logger.info(
            "payment processing started payment_id=%s",
            payment_id,
        )

        payment = await self._payments.get_by_id(payment_id)

        if payment is None:
            logger.warning(
                "payment processing skipped because payment was not found payment_id=%s",
                payment_id,
            )
            return

        logger.info(
            "payment loaded payment_id=%s status=%s webhook_sent=%s",
            payment.id,
            payment.status.value,
            payment.webhook_sent_at is not None,
        )

        if payment.status == PaymentStatus.PENDING:
            logger.info(
                "gateway processing started payment_id=%s",
                payment.id,
            )

            status = await self._gateway.process()

            logger.info(
                "gateway processing finished payment_id=%s result_status=%s",
                payment.id,
                status.value,
            )

            await self._payments.mark_processed(payment, status)
            await self._session.commit()

            logger.info(
                "payment status committed payment_id=%s status=%s",
                payment.id,
                status.value,
            )

        else:
            logger.info(
                "gateway processing skipped because payment already processed payment_id=%s status=%s",
                payment.id,
                payment.status.value,
            )

        if payment.webhook_sent_at is None:
            logger.info(
                "webhook sending started payment_id=%s webhook_url=%s",
                payment.id,
                payment.webhook_url,
            )

            await self._webhook_client.send_payment_result(
                payment=payment,
                correlation_id=correlation_id,
            )

            await self._payments.mark_webhook_sent(payment)
            await self._session.commit()

            logger.info(
                "webhook sent and committed payment_id=%s",
                payment.id,
            )

        else:
            logger.info(
                "webhook sending skipped because webhook already sent payment_id=%s",
                payment.id,
            )

        logger.info(
            "payment processing finished payment_id=%s status=%s",
            payment.id,
            payment.status.value,
        )