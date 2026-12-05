# Общий сервис уведомлений: принимает запросы от других контекстов.
# В учебной версии письмо не отправляется, а сохраняется в таблицу notifications.
from sqlmodel import Session
from models.notifications import Notification


def notify(session: Session, recipient_id: int, type_: str, text: str, channel: str = "email"):
    session.add(Notification(recipient_id=recipient_id, type=type_, text=text, channel=channel))
