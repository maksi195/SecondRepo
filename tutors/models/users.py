# К1. Учётные записи
from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel, EmailStr, Field as PField
from pydantic import NaiveDatetime
from sqlmodel import SQLModel, Field


class User(SQLModel, table=True):
    __tablename__ = "users"
    id: Optional[int] = Field(default=None, primary_key=True)
    full_name: str
    email: str = Field(index=True, unique=True)
    password_hash: str
    role: str                      # student | tutor | admin
    status: str = "pending_confirm"  # pending_confirm | active | blocked
    created_at: NaiveDatetime = Field(default_factory=datetime.now)


class AuthSession(SQLModel, table=True):
    __tablename__ = "sessions"
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    token_hash: str = Field(index=True)
    refresh_hash: str = Field(index=True)
    expires_at: NaiveDatetime
    refresh_expires_at: NaiveDatetime


class EmailConfirmation(SQLModel, table=True):
    __tablename__ = "email_confirmations"
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    token_hash: str = Field(index=True)
    expires_at: NaiveDatetime


class PasswordReset(SQLModel, table=True):
    __tablename__ = "password_resets"
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    token_hash: str = Field(index=True)
    expires_at: NaiveDatetime
    used: bool = False


# Схемы запросов
class RegisterIn(BaseModel):
    full_name: str = PField(min_length=2)
    email: EmailStr
    password: str = PField(min_length=6)
    role: Literal["student", "tutor"]

    model_config = {"json_schema_extra": {"example": {
        "full_name": "Иванов Иван", "email": "ivanov@mail.ru",
        "password": "123456", "role": "student"}}}


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenIn(BaseModel):
    token: str


class RefreshIn(BaseModel):
    refresh_token: str


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str
    new_password: str = PField(min_length=6)
