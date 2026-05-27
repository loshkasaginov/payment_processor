import asyncio
import logging
import random

from app.domain.enums import PaymentStatus


logger = logging.getLogger(__name__)


class PaymentGatewayEmulator:
    async def process(self) -> PaymentStatus:
        delay_seconds = random.uniform(2, 5)

        logger.info(
            "payment gateway emulator delay started delay_seconds=%.2f",
            delay_seconds,
        )

        await asyncio.sleep(delay_seconds)

        status = (
            PaymentStatus.SUCCEEDED
            if random.random() < 0.9
            else PaymentStatus.FAILED
        )

        logger.info(
            "payment gateway emulator result status=%s",
            status.value,
        )

        return status