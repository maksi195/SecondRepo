# К3. Заявки и бронирование (UC-4 Заявка на занятие, UC-5 Бронирование и проведение занятия)
from datetime import datetime, date
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from database.connection import get_session
from models.users import User
from models.catalog import TutorProfile, Service, ScheduleSlot
from models.bookings import LessonRequest, Booking, RequestIn, BookingIn, RescheduleIn, CancelIn
from services.auth import current_user, require_role
from services.notify import notify

request_router = APIRouter(tags=["К3. Заявки и бронирование"])
booking_router = APIRouter(tags=["К3. Заявки и бронирование"])

ACTIVE = ["awaiting_payment", "paid"]


@request_router.post("/", status_code=status.HTTP_201_CREATED)
def create_request(data: RequestIn, user: User = Depends(require_role("student")),
                   session: Session = Depends(get_session)) -> dict:
    service = session.get(Service, data.service_id)
    profile = session.get(TutorProfile, service.profile_id) if service else None
    if not service or not service.active or not profile or profile.status != "published":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Услуга недоступна")
    req = LessonRequest(student_id=user.id, tutor_id=profile.user_id, service_id=service.id,
                        desired_at=data.desired_at, comment=data.comment)
    session.add(req); session.commit(); session.refresh(req)
    notify(session, profile.user_id, "new_request", f"Новая заявка №{req.id} на «{service.subject}»")
    session.commit()
    return {"message": "Заявка отправлена", "id": req.id, "status": req.status}


@request_router.get("/")
def my_requests(user: User = Depends(current_user), session: Session = Depends(get_session)) -> list:
    field = LessonRequest.student_id if user.role == "student" else LessonRequest.tutor_id
    return [r.model_dump() for r in session.exec(select(LessonRequest).where(field == user.id)).all()]


def tutor_request(session: Session, request_id: int, user: User) -> LessonRequest:
    req = session.get(LessonRequest, request_id)
    if not req or req.tutor_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Заявка не найдена")
    if req.status != "sent":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Заявка уже обработана")
    return req


@request_router.post("/{request_id}/accept")
def accept_request(request_id: int, user: User = Depends(require_role("tutor")),
                   session: Session = Depends(get_session)) -> dict:
    req = tutor_request(session, request_id, user)
    req.status = "accepted"
    notify(session, req.student_id, "request_accepted", f"Заявка №{req.id} принята, выберите слот")
    session.add(req); session.commit()
    return {"message": "Заявка принята", "id": req.id, "status": req.status}


@request_router.post("/{request_id}/reject")
def reject_request(request_id: int, user: User = Depends(require_role("tutor")),
                   session: Session = Depends(get_session)) -> dict:
    req = tutor_request(session, request_id, user)
    req.status = "rejected"
    notify(session, req.student_id, "request_rejected", f"Заявка №{req.id} отклонена")
    session.add(req); session.commit()
    return {"message": "Заявка отклонена", "id": req.id, "status": req.status}


def check_slot(session: Session, tutor_id: int, slot_id: int, lesson_date: date, skip_booking: int = 0):
    slot = session.get(ScheduleSlot, slot_id)
    profile = session.get(TutorProfile, slot.profile_id) if slot else None
    if not slot or profile.user_id != tutor_id or lesson_date.weekday() != slot.day_of_week:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="Выбранное время вне расписания репетитора")
    lesson_at = datetime.combine(lesson_date, slot.time_from)
    busy = session.exec(select(Booking).where(Booking.slot_id == slot_id, Booking.lesson_at == lesson_at,
                                              Booking.status.in_(ACTIVE), Booking.id != skip_booking)).first()
    if busy:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Слот уже занят")
    return lesson_at


@booking_router.post("/", status_code=status.HTTP_201_CREATED)
def create_booking(data: BookingIn, user: User = Depends(require_role("student")),
                   session: Session = Depends(get_session)) -> dict:
    req = session.get(LessonRequest, data.request_id)
    if not req or req.student_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Заявка не найдена")
    if req.status != "accepted":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Заявка не принята репетитором")
    if session.exec(select(Booking).where(Booking.request_id == req.id, Booking.status.in_(ACTIVE + ["done"]))).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Бронь по заявке уже создана")
    lesson_at = check_slot(session, req.tutor_id, data.slot_id, data.lesson_date)
    service = session.get(Service, req.service_id)
    b = Booking(request_id=req.id, student_id=user.id, tutor_id=req.tutor_id, slot_id=data.slot_id,
                lesson_at=lesson_at, price=service.price)
    session.add(b); session.commit(); session.refresh(b)
    notify(session, req.tutor_id, "booking_created", f"Бронь №{b.id} на {lesson_at:%d.%m.%Y %H:%M}")
    session.commit()
    return {"message": "Бронь создана, ожидает оплаты", "id": b.id, "status": b.status, "price": b.price}


@booking_router.get("/")
def my_bookings(user: User = Depends(current_user), session: Session = Depends(get_session)) -> list:
    field = Booking.student_id if user.role == "student" else Booking.tutor_id
    return [b.model_dump() for b in session.exec(select(Booking).where(field == user.id)).all()]


def participant_booking(session: Session, booking_id: int, user: User) -> Booking:
    b = session.get(Booking, booking_id)
    if not b or user.id not in (b.student_id, b.tutor_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Бронь не найдена")
    return b


@booking_router.post("/{booking_id}/cancel")
def cancel_booking(booking_id: int, data: CancelIn, user: User = Depends(current_user),
                   session: Session = Depends(get_session)) -> dict:
    b = participant_booking(session, booking_id, user)
    if b.status not in ACTIVE:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Проведённую или отменённую бронь отменить нельзя")
    b.status, b.cancel_reason = "cancelled", data.reason
    other = b.tutor_id if user.id == b.student_id else b.student_id
    notify(session, other, "booking_cancelled", f"Бронь №{b.id} отменена: {data.reason}")
    session.add(b); session.commit()
    return {"message": "Бронь отменена, слот освобождён", "id": b.id, "status": b.status}


@booking_router.post("/{booking_id}/reschedule")
def reschedule_booking(booking_id: int, data: RescheduleIn, user: User = Depends(current_user),
                       session: Session = Depends(get_session)) -> dict:
    b = participant_booking(session, booking_id, user)
    if b.status not in ACTIVE:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Бронь нельзя перенести")
    b.lesson_at = check_slot(session, b.tutor_id, data.slot_id, data.lesson_date, skip_booking=b.id)
    b.slot_id = data.slot_id
    other = b.tutor_id if user.id == b.student_id else b.student_id
    notify(session, other, "booking_moved", f"Бронь №{b.id} перенесена на {b.lesson_at:%d.%m.%Y %H:%M}")
    session.add(b); session.commit()
    return {"message": "Бронь перенесена", "id": b.id, "lesson_at": b.lesson_at.isoformat()}


@booking_router.post("/{booking_id}/complete")
def complete_booking(booking_id: int, user: User = Depends(require_role("tutor")),
                     session: Session = Depends(get_session)) -> dict:
    b = participant_booking(session, booking_id, user)
    if b.status != "paid":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Неоплаченное занятие подтвердить нельзя")
    b.status, b.done_at = "done", datetime.now()
    notify(session, b.student_id, "lesson_done", f"Занятие №{b.id} проведено, можно оставить отзыв")
    session.add(b); session.commit()
    return {"message": "Проведение занятия подтверждено", "id": b.id, "status": b.status}
