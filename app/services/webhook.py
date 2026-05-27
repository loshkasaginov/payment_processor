import asyncio
import logging
from decimal import Decimal

import httpx

from app.core.config import settings
from app.models.payment import Payment
from app.schemas.events import PaymentWebhookPayload


logger = logging.getLogger(__name__)


class WebhookClient:
    async def send_payment_result(
        self,
        payment: Payment,
        correlation_id: str,
    ) -> None:
        payload = PaymentWebhookPayload(
            payment_id=payment.id,
            status=payment.status,
            amount=self._decimal_to_str(payment.amount),
            currency=payment.currency.value,
            description=payment.description,
            metadata=payment.metadata_,
            correlation_id=correlation_id,
            created_at=payment.created_at,
            processed_at=payment.processed_at,
        ).model_dump(mode="json")

        last_error: Exception | None = None

        for attempt in range(1, settings.webhook_max_attempts + 1):
            try:
                logger.info(
                    "webhook attempt started payment_id=%s attempt=%s url=%s",
                    payment.id,
                    attempt,
                    payment.webhook_url,
                )

                async with httpx.AsyncClient(
                    timeout=settings.webhook_timeout_seconds,
                ) as client:
                    response = await client.post(
                        payment.webhook_url,
                        json=payload,
                        headers={
                            "X-Correlation-ID": correlation_id,
                        },
                    )

                    logger.info(
                        "webhook response received payment_id=%s attempt=%s status_code=%s",
                        payment.id,
                        attempt,
                        response.status_code,
                    )

                    response.raise_for_status()

                logger.info(
                    "webhook attempt succeeded payment_id=%s attempt=%s",
                    payment.id,
                    attempt,
                )

                return

            except httpx.HTTPStatusError as exc:
                last_error = exc

                logger.warning(
                    "webhook attempt failed with bad http status payment_id=%s attempt=%s status_code=%s url=%s",
                    payment.id,
                    attempt,
                    exc.response.status_code,
                    payment.webhook_url,
                )

            except httpx.HTTPError as exc:
                last_error = exc

                logger.warning(
                    "webhook attempt failed with http error payment_id=%s attempt=%s error=%s url=%s",
                    payment.id,
                    attempt,
                    repr(exc),
                    payment.webhook_url,
                )

            if attempt == settings.webhook_max_attempts:
                break

            delay_seconds = 2 ** (attempt - 1)

            logger.info(
                "webhook retry sleeping payment_id=%s next_attempt=%s delay_seconds=%s",
                payment.id,
                attempt + 1,
                delay_seconds,
            )

            await asyncio.sleep(delay_seconds)

        if last_error is not None:
            logger.error(
                "webhook sending finally failed payment_id=%s attempts=%s error=%s",
                payment.id,
                settings.webhook_max_attempts,
                repr(last_error),
            )
            raise last_error

    @staticmethod
    def _decimal_to_str(value: Decimal) -> str:
        return format(value, "f")