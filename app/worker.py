import asyncio
import logging

from app.core.config import settings
from app.core.logging import setup_logging


setup_logging(settings.log_level)

logger = logging.getLogger(__name__)


async def main() -> None:
    from app.messaging.consumer import stream_app

    logger.info("consumer worker starting")
    await stream_app.run()


if __name__ == "__main__":
    asyncio.run(main())