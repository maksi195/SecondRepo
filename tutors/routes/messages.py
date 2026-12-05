# К5. Сообщения и отзывы (UC-7 Обмен сообщениями, UC-8 Оставление отзыва)
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from database.connection import get_session
from models.users import User
from models.bookings import LessonRequest, Booking
from models.catalog import TutorProfile
from models.messages import Dialog, Message, Review, MessageIn, ReviewIn
from services.auth import current_user, require_role
from services.notify import notify

message_router = APIRouter(tags=["К5. Сообщения и отзывы"])
review_router = APIRouter(tags=["К5. Сообщения и отзывы"])

FORBIDDEN_WORDS = ["казино", "ставки"]  # запрещённое содержимое (учебный список)


def dialog_for(session: Session, request_id: int, user: User) -> tuple:
    req = session.get(LessonRequest, request_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Заявка не найдена")
    if user.id not in (req.student_id, req.tutor_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Чат доступен только участникам заявки")
    d = session.exec(select(Dialog).where(Dialog.request_id == request_id)).first()
    if not d:
        d = Dialog(request_id=request_id)
        session.add(d); session.commit(); session.refresh(d)
    return req, d


@message_router.get("/{request_id}/messages")
def history(request_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)) -> list:
    _, d = dialog_for(session, request_id, user)
    msgs = session.exec(select(Message).where(Message.dialog_id == d.id).order_by(Message.id)).all()
    return [m.model_dump() for m in msgs]


@message_router.post("/{request_id}/messages", status_code=status.HTTP_201_CREATED)
def send(request_id: int, data: MessageIn, user: User = Depends(current_user),
         session: Session = Depends(get_session)) -> dict:
    req, d = dialog_for(session, request_id, user)
    text = data.text.strip()
    if not text:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Пустое сообщение не принимается")
    if any(w in text.lower() for w in FORBIDDEN_WORDS):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Сообщение содержит запрещённое содержимое")
    m = Message(dialog_id=d.id, sender_id=user.id, text=text)
    session.add(m)
    notify(session, req.tutor_id if user.id == req.student_id else req.student_id, "new_message",
           f"Новое сообщение по заявке №{req.id}")
    session.commit(); session.refresh(m)
    return {"message": "Сообщение отправлено", "id": m.id}


def recalc_rating(session: Session, tutor_id: int):
    reviews = session.exec(select(Review).where(Review.tutor_id == tutor_id, Review.status == "published")).all()
    p = session.exec(select(TutorProfile).where(TutorProfile.user_id == tutor_id)).first()
    if p:
        p.reviews_count = len(reviews)
        p.rating_avg = round(sum(r.rating for r in reviews) / len(reviews), 2) if reviews else 0.0
        session.add(p)


@review_router.post("/", status_code=status.HTTP_201_CREATED)
def create_review(data: ReviewIn, user: User = Depends(require_role("student")),
                  session: Session = Depends(get_session)) -> dict:
    b = session.get(Booking, data.booking_id)
    if not b or b.student_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Бронь не найдена")
    if b.status != "done":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Отзыв доступен после проведения занятия")
    if session.exec(select(Review).where(Review.booking_id == b.id)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Отзыв по этой брони уже оставлен")
    r = Review(booking_id=b.id, student_id=user.id, tutor_id=b.tutor_id, rating=data.rating, text=data.text)
    session.add(r); session.commit(); session.refresh(r)
    recalc_rating(session, b.tutor_id); session.commit()
    return {"message": "Отзыв опубликован", "id": r.id, "status": r.status}
