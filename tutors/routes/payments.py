# К4. Оплата (UC-6 Оплата занятия). Учебный платёжный шлюз: денежные переводы не выполняются.
import secrets
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from database.connection import get_session
from models.users import User
from models.bookings import Booking
from models.payments import Payment, GatewayEvent, PaymentIn, CallbackIn
from services.auth import current_user, require_role
from services.notify import notify

payment_router = APIRouter(tags=["К4. Оплата"])


@payment_router.post("/", status_code=status.HTTP_201_CREATED)
def create_payment(data: PaymentIn, user: User = Depends(require_role("student")),
                   session: Session = Depends(get_session)) -> dict:
    b = session.get(Booking, data.booking_id)
    if not b or b.student_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Бронь не найдена")
    if b.status != "awaiting_payment":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Бронь не ожидает оплаты")
    p = Payment(booking_id=b.id, student_id=user.id, amount=b.price, gateway_id="gw-" + secrets.token_hex(6))
    session.add(p); session.commit(); session.refresh(p)
    return {"message": "Платёж создан", "id": p.id, "amount": p.amount, "status": p.status,
            "gateway_id": p.gateway_id, "gateway_url": f"/pay/{p.gateway_id}"}


@payment_router.post("/callback")
def gateway_callback(data: CallbackIn, session: Session = Depends(get_session)) -> dict:
    p = session.exec(select(Payment).where(Payment.gateway_id == data.gateway_id)).first()
    if not p:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Платёж не найден")
    if session.exec(select(GatewayEvent).where(GatewayEvent.event_id == data.event_id)).first():
        return {"message": "Событие уже обработано", "payment_status": p.status}
    session.add(GatewayEvent(payment_id=p.id, event_id=data.event_id, event_type=data.result))
    b = session.get(Booking, p.booking_id)
    if data.result == "success" and p.status == "pending":
        p.status, p.paid_at = "success", datetime.now()
        b.status = "paid"
        notify(session, b.student_id, "payment_success", f"Оплата брони №{b.id} прошла")
        notify(session, b.tutor_id, "payment_success", f"Бронь №{b.id} оплачена")
    elif data.result == "failed" and p.status == "pending":
        p.status = "failed"
        notify(session, b.student_id, "payment_failed", f"Оплата брони №{b.id} не прошла, повторите")
    session.add(p); session.add(b); session.commit()
    return {"message": "Событие обработано", "payment_status": p.status, "booking_status": b.status}


@payment_router.get("/")
def my_payments(user: User = Depends(current_user), session: Session = Depends(get_session)) -> list:
    return [p.model_dump() for p in session.exec(select(Payment).where(Payment.student_id == user.id)).all()]
