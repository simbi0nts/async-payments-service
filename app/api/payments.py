import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.api.deps import get_payment_service, verify_api_key
from app.exceptions import InvalidCurrencyError, PaymentNotFoundError
from app.schemas import PaymentCreate, PaymentCreatedResponse, PaymentResponse
from app.services.payment import PaymentService

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])


@router.post("", status_code=status.HTTP_202_ACCEPTED, response_model=PaymentCreatedResponse)
async def create_payment(
    body: PaymentCreate,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    service: PaymentService = Depends(get_payment_service),
    _: str = Depends(verify_api_key),
) -> PaymentCreatedResponse:
    try:
        payment = await service.create_payment(body, idempotency_key)
    except InvalidCurrencyError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    return PaymentCreatedResponse(
        payment_id=payment.id,
        status=payment.status,
        created_at=payment.created_at,
    )


@router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment(
    payment_id: uuid.UUID,
    service: PaymentService = Depends(get_payment_service),
    _: str = Depends(verify_api_key),
) -> PaymentResponse:
    try:
        payment = await service.get_payment(payment_id)
    except PaymentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found") from exc

    return PaymentResponse.model_validate(payment)
