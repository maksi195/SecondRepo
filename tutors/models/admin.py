# К6. Администрирование
from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel
from pydantic import NaiveDatetime
from sqlmodel import SQLModel, Field


class ModerationLog(SQLModel, table=True):
    __tablename__ = "moderation_log"
    id: Optional[int] = Field(default=None, primary_key=True)
    admin_id: int = Field(foreign_key="users.id")
    object_type: str
    object_id: int
    action: str
    reason: str = ""
    created_at: NaiveDatetime = Field(default_factory=datetime.now)


class Permission(SQLModel, table=True):
    __tablename__ = "permissions"
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    right: str                # users | content | permissions | reports
    allowed: bool = True


class VerifyIn(BaseModel):
    decision: Literal["publish", "hide"]
    reason: str = ""


class PermissionIn(BaseModel):
    user_id: int
    right: Literal["users", "content", "permissions", "reports"]
    allowed: bool
