import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from app.api.payments import router as payments_router
from app.broker import broker
from app.config import settings
from app.database import AsyncSessionLocal
from app.services.outbox import OutboxService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def outbox_publisher() -> None:
    """Polls the outbox table and publishes unpublished events to RabbitMQ."""
    logger.info("Outbox publisher started")
    while True:
        try:
            async with AsyncSessionLocal() as db:
                outbox_service = OutboxService(db)
                published = await outbox_service.publish_pending()
                if published:
                    logger.debug(f"Published {published} outbox event(s)")
        except Exception as e:
            logger.error(f"Outbox publisher error: {e}")

        await asyncio.sleep(settings.OUTBOX_POLL_INTERVAL)


async def _connect_broker(attempts: int = 10, delay: float = 3.0) -> None:
    for attempt in range(1, attempts + 1):
        try:
            await broker.connect()
            logger.info("Connected to RabbitMQ")
            return
        except Exception as exc:
            if attempt == attempts:
                raise
            logger.warning(f"RabbitMQ not ready (attempt {attempt}/{attempts}): {exc} - retrying in {delay}s")
            await asyncio.sleep(delay)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await _connect_broker()
    task = asyncio.create_task(outbox_publisher())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task
    await broker.close()


app = FastAPI(title="Payment Service", lifespan=lifespan)
app.include_router(payments_router)
