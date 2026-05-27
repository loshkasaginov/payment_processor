from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.enums import OutboxStatus
from app.models.outbox import OutboxEvent


class OutboxRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, event: OutboxEvent) -> None:
        self._session.add(event)

    async def get_pending_batch(self, limit: int) -> list[OutboxEvent]:
        now = datetime.now(timezone.utc)
        result = await self._session.execute(
            select(OutboxEvent)
            .where(
                OutboxEvent.status == OutboxStatus.PENDING,
                OutboxEvent.next_attempt_at <= now,
            )
            .order_by(OutboxEvent.created_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return list(result.scalars().all())

    async def mark_published(self, event: OutboxEvent) -> None:
        event.status = OutboxStatus.PUBLISHED
        event.published_at = datetime.now(timezone.utc)
        await self._session.flush()

    async def mark_publish_failed(self, event: OutboxEvent, error: Exception) -> None:
        event.attempts += 1
        if event.attempts >= settings.outbox_max_attempts:
            event.status = OutboxStatus.FAILED
        else:
            delay = min(2 ** event.attempts, 60)
            event.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
        await self._session.flush()
