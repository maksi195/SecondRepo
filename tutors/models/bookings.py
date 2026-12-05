# К3. Заявки и бронирование
from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel
from pydantic import NaiveDatetime
from sqlmodel import SQLModel, Field


class LessonRequest(SQLModel, table=True):
    __tablename__ = "requests"
    id: Optional[int] = Field(default=None, primary_key=True)
    student_id: int = Field(foreign_key="users.id")
    tutor_id: int = Field(foreign_key="users.id")
    service_id: int = Field(foreign_key="services.id")
    desired_at: NaiveDatetime
    comment: str = ""
    status: str = "sent"      # sent | accepted | rejected


class Booking(SQLModel, table=True):
    __tablename__ = "bookings"
    id: Optional[int] = Field(default=None, primary_key=True)
    request_id: int = Field(foreign_key="requests.id")
    student_id: int = Field(foreign_key="users.id")
    tutor_id: int = Field(foreign_key="users.id")
    slot_id: int = Field(foreign_key="schedule_slots.id")
    lesson_at: NaiveDatetime
    price: int
    status: str = "awaiting_payment"  # awaiting_payment | paid | done | cancelled
    done_at: Optional[NaiveDatetime] = None
    cancel_reason: Optional[str] = None


class RequestIn(BaseModel):
    service_id: int
    desired_at: NaiveDatetime
    comment: str = ""

    model_config = {"json_schema_extra": {"example": {
        "service_id": 1, "desired_at": "2026-12-14T18:00:00", "comment": "Подготовка к ЕГЭ"}}}


class BookingIn(BaseModel):
    request_id: int
    slot_id: int
    lesson_date: date

    model_config = {"json_schema_extra": {"example": {
        "request_id": 1, "slot_id": 1, "lesson_date": "2026-12-14"}}}


class RescheduleIn(BaseModel):
    slot_id: int
    lesson_date: date


class CancelIn(BaseModel):
    reason: str

    model_config = {"json_schema_extra": {"example": {"reason": "Заболел"}}}
