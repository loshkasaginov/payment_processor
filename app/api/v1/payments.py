import logging
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.context import get_correlation_id
from app.core.security import require_api_key
from app.db.session import get_session
from app.repositories.payments import PaymentRepository
from app.schemas.payments import (
    PaymentCreateRequest,
    PaymentCreateResponse,
    PaymentResponse,
)
from app.services.payment_service import PaymentService


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/payments",
    tags=["payments"],
    dependencies=[Depends(require_api_key)],
)


@router.post(
    "",
    response_model=PaymentCreateResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_payment(
    payload: PaymentCreateRequest,
    session: AsyncSession = Depends(get_session),
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
        max_length=255,
    ),
) -> PaymentCreateResponse:
    correlation_id = get_correlation_id()

    logger.info(
        "create payment request received amount=%s currency=%s idempotency_key=%s webhook_url=%s",
        payload.amount,
        payload.currency.value,
        idempotency_key,
        payload.webhook_url,
    )

    service = PaymentService(session)

    payment = await service.create_payment(
        payload=payload,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
    )

    await session.commit()
    await session.refresh(payment)

    logger.info(
        "create payment request accepted payment_id=%s status=%s",
        payment.id,
        payment.status.value,
    )

    return PaymentCreateResponse(
        payment_id=payment.id,
        status=payment.status,
        created_at=payment.created_at,
    )


@router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment(
    payment_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> PaymentResponse:
    logger.info(
        "get payment request received payment_id=%s",
        payment_id,
    )

    payment = await PaymentRepository(session).get_by_id(payment_id)

    if payment is None:
        logger.warning(
            "payment not found payment_id=%s",
            payment_id,
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found",
        )

    logger.info(
        "payment found payment_id=%s status=%s",
        payment.id,
        payment.status.value,
    )

    return PaymentResponse(
        id=payment.id,
        amount=payment.amount,
        currency=payment.currency,
        description=payment.description,
        metadata=payment.metadata_,
        status=payment.status,
        idempotency_key=payment.idempotency_key,
        webhook_url=payment.webhook_url,
        created_at=payment.created_at,
        processed_at=payment.processed_at,
        webhook_sent_at=payment.webhook_sent_at,
    )