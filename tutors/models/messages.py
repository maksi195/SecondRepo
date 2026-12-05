# К5. Сообщения и отзывы
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field as PField
from pydantic import NaiveDatetime
from sqlmodel import SQLModel, Field


class Dialog(SQLModel, table=True):
    __tablename__ = "dialogs"
    id: Optional[int] = Field(default=None, primary_key=True)
    request_id: int = Field(foreign_key="requests.id", unique=True)


class Message(SQLModel, table=True):
    __tablename__ = "messages"
    id: Optional[int] = Field(default=None, primary_key=True)
    dialog_id: int = Field(foreign_key="dialogs.id")
    sender_id: int = Field(foreign_key="users.id")
    text: str
    created_at: NaiveDatetime = Field(default_factory=datetime.now)


class Review(SQLModel, table=True):
    __tablename__ = "reviews"
    id: Optional[int] = Field(default=None, primary_key=True)
    booking_id: int = Field(foreign_key="bookings.id", unique=True)
    student_id: int = Field(foreign_key="users.id")
    tutor_id: int = Field(foreign_key="users.id")
    rating: int
    text: str
    status: str = "published"  # published | hidden


class MessageIn(BaseModel):
    text: str

    model_config = {"json_schema_extra": {"example": {"text": "Здравствуйте! Когда удобно начать?"}}}


class ReviewIn(BaseModel):
    booking_id: int
    rating: int = PField(ge=1, le=5)
    text: str = PField(min_length=1)

    model_config = {"json_schema_extra": {"example": {
        "booking_id": 1, "rating": 5, "text": "Отличное занятие"}}}
