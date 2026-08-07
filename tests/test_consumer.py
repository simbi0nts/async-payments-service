import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models import Payment, PaymentStatus


def make_payment(db_session, status=PaymentStatus.PENDING):
    p = Payment(
        id=uuid.uuid4(),
        amount=100,
        currency="RUB",
        status=status,
        idempotency_key=str(uuid.uuid4()),
    )
    db_session.add(p)
    return p


@pytest.mark.asyncio
async def test_send_webhook_success():
    from app.main_consumer import _send_webhook

    with patch("app.main_consumer.httpx.AsyncClient") as mock_cls:
        mock_client = AsyncMock()
        mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_client.post = AsyncMock(return_value=MagicMock(raise_for_status=lambda: None))

        await _send_webhook("http://example.com/hook", {"status": "succeeded"})
        mock_client.post.assert_called_once()


@pytest.mark.asyncio
async def test_send_webhook_retries_then_gives_up():
    from app.main_consumer import _send_webhook

    with (
        patch("app.main_consumer.httpx.AsyncClient") as mock_cls,
        patch("app.main_consumer.asyncio.sleep") as mock_sleep,
    ):
        mock_client = AsyncMock()
        mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_client.post = AsyncMock(side_effect=Exception("connection refused"))

        await _send_webhook("http://bad.host/hook", {"status": "failed"})

        assert mock_client.post.call_count == 3  # WEBHOOK_MAX_ATTEMPTS
        assert mock_sleep.call_count == 2  # sleeps between retries, not after last


@pytest.mark.asyncio
async def test_simulate_gateway_returns_bool():
    from app.main_consumer import _simulate_gateway

    with patch("app.main_consumer.asyncio.sleep"):
        result = await _simulate_gateway("some-id")
    assert isinstance(result, bool)
