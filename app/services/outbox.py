import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.broker import broker, payments_queue
from app.repositories.outbox import OutboxRepository
from app.schemas import PaymentMessage

logger = logging.getLogger(__name__)


class OutboxService:
    def __init__(self, session: AsyncSession) -> None:
        self._outbox = OutboxRepository(session)
        self._session = session

    async def publish_pending(self, limit: int = 50) -> int:
        events = await self._outbox.get_unpublished(limit)

        for event in events:
            message = PaymentMessage(**event.payload)
            await broker.publish(message, queue=payments_queue)
            await self._outbox.mark_published(event)
            logger.info(f"Published outbox event for payment {event.payment_id}")

        if events:
            await self._session.commit()

        return len(events)
