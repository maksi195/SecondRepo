# Общий сервис уведомлений: просмотр своих уведомлений
from fastapi import APIRouter, Depends
from sqlmodel import Session, select
from database.connection import get_session
from models.users import User
from models.notifications import Notification
from services.auth import current_user

notification_router = APIRouter(tags=["Уведомления"])


@notification_router.get("/")
def my_notifications(user: User = Depends(current_user), session: Session = Depends(get_session)) -> list:
    rows = session.exec(select(Notification).where(Notification.recipient_id == user.id)
                        .order_by(Notification.id.desc())).all()
    return [n.model_dump() for n in rows]
