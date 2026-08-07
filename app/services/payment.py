import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import InvalidCurrencyError, PaymentNotFoundError
from app.models import Payment
from app.repositories.currency import CurrencyRepository
from app.repositories.outbox import OutboxRepository
from app.repositories.payment import PaymentRepository
from app.schemas import PaymentCreate, PaymentMessage


class PaymentService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._payments = PaymentRepository(session)
        self._currencies = CurrencyRepository(session)
        self._outbox = OutboxRepository(session)

    async def create_payment(self, body: PaymentCreate, idempotency_key: str) -> Payment:
        existing = await self._payments.get_by_idempotency_key(idempotency_key)
        if existing:
            return existing

        if not await self._currencies.exists(body.currency):
            raise InvalidCurrencyError(body.currency)

        payment = await self._payments.create(
            amount=body.amount,
            currency=body.currency,
            description=body.description,
            metadata=body.metadata,
            idempotency_key=idempotency_key,
            webhook_url=body.webhook_url,
        )

        message = PaymentMessage(
            payment_id=payment.id,
            amount=payment.amount,
            currency=payment.currency,
            webhook_url=payment.webhook_url,
        )
        await self._outbox.create(payment.id, message.model_dump(mode="json"))
        await self._session.commit()

        return payment

    async def get_payment(self, payment_id: uuid.UUID) -> Payment:
        payment = await self._payments.get_by_id(payment_id)
        if not payment:
            raise PaymentNotFoundError()
        return payment
