import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OutboxEvent


class OutboxRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, payment_id: uuid.UUID, payload: dict) -> OutboxEvent:
        event = OutboxEvent(payment_id=payment_id, payload=payload)
        self._session.add(event)
        return event

    async def get_unpublished(self, limit: int = 50) -> list[OutboxEvent]:
        return list(
            await self._session.scalars(
                select(OutboxEvent)
                .where(OutboxEvent.published == False)  # noqa: E712
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
        )

    async def mark_published(self, event: OutboxEvent) -> None:
        event.published = True
        event.published_at = datetime.now(tz=UTC)
