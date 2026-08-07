import asyncio
import logging
import random
from datetime import UTC, datetime

import httpx
from faststream import FastStream
from faststream.rabbit import RabbitMessage

from app.broker import broker, dlq, dlx, payments_queue
from app.database import AsyncSessionLocal
from app.models import PaymentStatus
from app.repositories.payment import PaymentRepository
from app.schemas import PaymentMessage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastStream(broker)

MAX_ATTEMPTS = 3
WEBHOOK_MAX_ATTEMPTS = 3


async def _simulate_gateway(payment_id: str) -> bool:
    """2–5s delay, 90% success / 10% failure."""
    await asyncio.sleep(random.uniform(2, 5))
    return random.random() < 0.9


async def _send_webhook(url: str, payload: dict, attempt: int = 0) -> None:
    """Delivers webhook with exponential backoff; logs permanently on final failure."""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            logger.info(f"Webhook delivered to {url}")
    except Exception as exc:
        next_attempt = attempt + 1
        if next_attempt < WEBHOOK_MAX_ATTEMPTS:
            delay = 2**attempt  # 1s -> 2s -> 4s
            logger.warning(f"Webhook failed ({next_attempt}/{WEBHOOK_MAX_ATTEMPTS}), retry in {delay}s: {exc}")
            await asyncio.sleep(delay)
            await _send_webhook(url, payload, next_attempt)
        else:
            logger.error(f"Webhook permanently failed after {WEBHOOK_MAX_ATTEMPTS} attempts: {exc}")


@broker.subscriber(payments_queue)
async def process_payment(msg: PaymentMessage, raw: RabbitMessage) -> None:
    headers = raw.headers or {}
    attempt = int(headers.get("x-attempt", 0))

    logger.info(f"Processing payment {msg.payment_id} (attempt {attempt + 1}/{MAX_ATTEMPTS})")

    try:
        async with AsyncSessionLocal() as db:
            payment_repo = PaymentRepository(db)
            payment = await payment_repo.get_by_id(msg.payment_id)
            if not payment:
                logger.error(f"Payment {msg.payment_id} not found - discarding")
                await raw.ack()
                return

            # Idempotency: skip if already processed by a previous attempt
            if payment.status != PaymentStatus.PENDING:
                logger.info(f"Payment {msg.payment_id} already {payment.status.value} - skipping")
                await raw.ack()
                return

            succeeded = await _simulate_gateway(str(msg.payment_id))
            payment = await payment_repo.update_status(
                payment,
                status=PaymentStatus.SUCCEEDED if succeeded else PaymentStatus.FAILED,
                processed_at=datetime.now(tz=UTC),
            )

        logger.info(f"Payment {msg.payment_id} -> {payment.status.value}")

        if msg.webhook_url:
            await _send_webhook(
                msg.webhook_url,
                {
                    "payment_id": str(msg.payment_id),
                    "status": payment.status.value,
                    "processed_at": payment.processed_at.isoformat(),
                },
            )

        await raw.ack()

    except Exception as exc:
        logger.error(f"Payment {msg.payment_id} processing error (attempt {attempt + 1}): {exc}")
        if attempt + 1 >= MAX_ATTEMPTS:
            logger.error(f"Payment {msg.payment_id} exhausted {MAX_ATTEMPTS} attempts - sending to DLQ")
            await raw.nack(requeue=False)  # dead-letter exchange routes this to payments.dlq
        else:
            # Exponential backoff then republish with incremented attempt counter
            delay = 2**attempt  # 1s -> 2s -> 4s
            await asyncio.sleep(delay)
            await broker.publish(
                msg,
                queue=payments_queue,
                headers={"x-attempt": attempt + 1},
            )
            await raw.ack()  # ack original; we've re-enqueued a new message


@broker.subscriber(dlq, exchange=dlx)
async def handle_dlq(msg: PaymentMessage) -> None:
    """Receives payments that exhausted all consumer retries."""
    logger.error(f"[DLQ] Payment {msg.payment_id} permanently failed - manual intervention required")


async def _run_consumer() -> None:
    for attempt in range(1, 11):
        try:
            await app.run()
            return
        except Exception as exc:
            if attempt == 10:
                raise
            logger.warning(f"Startup failed (attempt {attempt}/10): {exc} - retrying in 3s")
            await asyncio.sleep(3)


if __name__ == "__main__":
    asyncio.run(_run_consumer())
