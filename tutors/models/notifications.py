# Общий сервис уведомлений
from datetime import datetime
from typing import Optional
from pydantic import NaiveDatetime
from sqlmodel import SQLModel, Field


class Notification(SQLModel, table=True):
    __tablename__ = "notifications"
    id: Optional[int] = Field(default=None, primary_key=True)
    recipient_id: int = Field(foreign_key="users.id")
    channel: str = "email"
    type: str
    text: str
    status: str = "saved"     # учебная версия: письмо не отправляется, а сохраняется
    sent_at: NaiveDatetime = Field(default_factory=datetime.now)
