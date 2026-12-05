# К4. Оплата
from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel
from pydantic import NaiveDatetime
from sqlmodel import SQLModel, Field


class Payment(SQLModel, table=True):
    __tablename__ = "payments"
    id: Optional[int] = Field(default=None, primary_key=True)
    booking_id: int = Field(foreign_key="bookings.id")
    student_id: int = Field(foreign_key="users.id")
    amount: int
    status: str = "pending"   # pending | success | failed
    gateway_id: str
    paid_at: Optional[NaiveDatetime] = None


class GatewayEvent(SQLModel, table=True):
    __tablename__ = "gateway_events"
    id: Optional[int] = Field(default=None, primary_key=True)
    payment_id: int = Field(foreign_key="payments.id")
    event_id: str = Field(unique=True)
    event_type: str
    processing_status: str = "processed"


class PaymentIn(BaseModel):
    booking_id: int


class CallbackIn(BaseModel):
    event_id: str
    gateway_id: str
    result: Literal["success", "failed"]

    model_config = {"json_schema_extra": {"example": {
        "event_id": "evt-1", "gateway_id": "gw-1", "result": "success"}}}
