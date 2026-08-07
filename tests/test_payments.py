import uuid

import pytest

HEADERS = {"X-API-Key": "secret-api-key"}
IDEMPOTENCY_KEY = str(uuid.uuid4())


@pytest.mark.asyncio
async def test_create_payment(client):
    resp = await client.post(
        "/api/v1/payments",
        json={"amount": "150.00", "currency": "RUB", "description": "Test", "metadata": {"ref": "1"}},
        headers={**HEADERS, "Idempotency-Key": IDEMPOTENCY_KEY},
    )
    assert resp.status_code == 202
    data = resp.json()
    assert data["status"] == "pending"
    assert "payment_id" in data
    assert "created_at" in data


@pytest.mark.asyncio
async def test_create_payment_idempotency(client):
    """Same Idempotency-Key must return the same payment without creating a duplicate."""
    key = str(uuid.uuid4())
    payload = {"amount": "50.00", "currency": "USD"}

    r1 = await client.post(
        "/api/v1/payments",
        json=payload,
        headers={**HEADERS, "Idempotency-Key": key},
    )
    r2 = await client.post(
        "/api/v1/payments",
        json=payload,
        headers={**HEADERS, "Idempotency-Key": key},
    )

    assert r1.status_code == r2.status_code == 202
    assert r1.json()["payment_id"] == r2.json()["payment_id"]


@pytest.mark.asyncio
async def test_get_payment(client):
    key = str(uuid.uuid4())
    create = await client.post(
        "/api/v1/payments",
        json={"amount": "10.00", "currency": "EUR"},
        headers={**HEADERS, "Idempotency-Key": key},
    )
    payment_id = create.json()["payment_id"]

    resp = await client.get(f"/api/v1/payments/{payment_id}", headers=HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == payment_id
    assert data["status"] == "pending"
    assert data["currency"] == "EUR"


@pytest.mark.asyncio
async def test_get_payment_not_found(client):
    resp = await client.get(f"/api/v1/payments/{uuid.uuid4()}", headers=HEADERS)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_missing_api_key(client):
    resp = await client.post(
        "/api/v1/payments",
        json={"amount": "1.00", "currency": "RUB"},
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_missing_idempotency_key(client):
    resp = await client.post(
        "/api/v1/payments",
        json={"amount": "1.00", "currency": "RUB"},
        headers=HEADERS,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_invalid_currency(client):
    resp = await client.post(
        "/api/v1/payments",
        json={"amount": "1.00", "currency": "GBP"},
        headers={**HEADERS, "Idempotency-Key": str(uuid.uuid4())},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_negative_amount(client):
    resp = await client.post(
        "/api/v1/payments",
        json={"amount": "-5.00", "currency": "RUB"},
        headers={**HEADERS, "Idempotency-Key": str(uuid.uuid4())},
    )
    assert resp.status_code == 422
