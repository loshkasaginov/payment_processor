import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.domain.enums import PaymentStatus


class PaymentCreatedEvent(BaseModel):
    event_id: uuid.UUID
    payment_id: uuid.UUID
    attempt: int = 0
    correlation_id: str = "-"
    idempotency_key: str | None = None


class PaymentDeadLetterEvent(PaymentCreatedEvent):
    error: str
    failed_at: datetime


class PaymentWebhookPayload(BaseModel):
    payment_id: uuid.UUID
    status: PaymentStatus
    amount: str
    currency: str
    description: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    correlation_id: str
    created_at: datetime
    processed_at: datetime | None