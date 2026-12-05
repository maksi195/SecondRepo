# К2. Каталог репетиторов
from typing import Optional, Literal
from pydantic import BaseModel, Field as PField, model_validator
from datetime import time
from sqlmodel import SQLModel, Field


class TutorProfile(SQLModel, table=True):
    __tablename__ = "tutor_profiles"
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", unique=True)
    description: str = ""
    photo: str = ""
    experience_years: int = 0
    rating_avg: float = 0.0
    reviews_count: int = 0
    status: str = "pending"   # pending (ожидает верификации) | published | hidden


class Service(SQLModel, table=True):
    __tablename__ = "services"
    id: Optional[int] = Field(default=None, primary_key=True)
    profile_id: int = Field(foreign_key="tutor_profiles.id")
    subject: str
    format: str               # online | offline
    price: int
    active: bool = True


class ScheduleSlot(SQLModel, table=True):
    __tablename__ = "schedule_slots"
    id: Optional[int] = Field(default=None, primary_key=True)
    profile_id: int = Field(foreign_key="tutor_profiles.id")
    day_of_week: int          # 0 - понедельник ... 6 - воскресенье
    time_from: time
    time_to: time


class ProfileIn(BaseModel):
    description: str
    photo: str = ""
    experience_years: int = PField(ge=0)

    model_config = {"json_schema_extra": {"example": {
        "description": "Готовлю к ЕГЭ по математике", "photo": "photo.jpg", "experience_years": 5}}}


class ServiceIn(BaseModel):
    subject: str = PField(min_length=1)
    format: Literal["online", "offline"]
    price: int = PField(gt=0)
    active: bool = True

    model_config = {"json_schema_extra": {"example": {
        "subject": "Математика", "format": "online", "price": 1500, "active": True}}}


class SlotIn(BaseModel):
    day_of_week: int = PField(ge=0, le=6)
    time_from: time
    time_to: time

    @model_validator(mode="after")
    def check_time(self):
        if self.time_from >= self.time_to:
            raise ValueError("Время начала должно быть меньше времени окончания")
        return self

    model_config = {"json_schema_extra": {"example": {
        "day_of_week": 0, "time_from": "18:00", "time_to": "19:00"}}}
