import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models import PaymentStatus


class PaymentCreate(BaseModel):
    amount: Decimal = Field(gt=0, decimal_places=4)
    currency: str = Field(min_length=1, max_length=10)
    description: str | None = None
    metadata: dict | None = None
    webhook_url: str | None = None


class PaymentResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    amount: Decimal
    currency: str
    description: str | None
    metadata: dict | None = Field(default=None, validation_alias="extra")
    status: PaymentStatus
    idempotency_key: str
    webhook_url: str | None
    created_at: datetime
    processed_at: datetime | None


class PaymentCreatedResponse(BaseModel):
    payment_id: uuid.UUID
    status: PaymentStatus
    created_at: datetime


# Message published to RabbitMQ
class PaymentMessage(BaseModel):
    payment_id: uuid.UUID
    amount: Decimal
    currency: str
    webhook_url: str | None
