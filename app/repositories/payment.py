import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Payment, PaymentStatus


class PaymentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, payment_id: uuid.UUID) -> Payment | None:
        return await self._session.get(Payment, payment_id)

    async def get_by_idempotency_key(self, idempotency_key: str) -> Payment | None:
        return await self._session.scalar(
            select(Payment).where(Payment.idempotency_key == idempotency_key)
        )

    async def create(
        self,
        *,
        amount: Decimal,
        currency: str,
        description: str | None,
        metadata: dict | None,
        idempotency_key: str,
        webhook_url: str | None,
    ) -> Payment:
        payment = Payment(
            amount=amount,
            currency=currency,
            description=description,
            extra=metadata,
            status=PaymentStatus.PENDING,
            idempotency_key=idempotency_key,
            webhook_url=webhook_url,
        )
        self._session.add(payment)
        await self._session.flush()
        return payment

    async def update_status(
        self,
        payment: Payment,
        status: PaymentStatus,
        processed_at: datetime,
    ) -> Payment:
        payment.status = status
        payment.processed_at = processed_at
        await self._session.commit()
        return payment
