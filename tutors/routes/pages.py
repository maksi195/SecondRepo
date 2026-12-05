# ПР10. Страницы интерфейса пользователя на шаблонизаторе Jinja2
import secrets
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from sqlmodel import Session, select
from database.connection import get_session
from models.users import User, EmailConfirmation
from models.catalog import TutorProfile, Service, ScheduleSlot
from models.bookings import LessonRequest, Booking
from models.payments import Payment
from models.messages import Dialog, Message, Review
from models.admin import ModerationLog
from models.notifications import Notification
from services.auth import optional_user, hash_token
from routes.catalog import search_profiles, profile_card
from routes.admin import summary as admin_summary

templates = Jinja2Templates(directory="templates")
page_router = APIRouter(include_in_schema=False)

DAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
FORMATS = {"online": "онлайн", "offline": "очно"}
ROLES = {"student": "Ученик", "tutor": "Репетитор", "admin": "Администратор"}
LABELS = {"awaiting_payment": "Ожидает оплаты", "paid": "Оплачено", "done": "Проведено", "cancelled": "Отменено",
          "sent": "Отправлена", "accepted": "Принята", "rejected": "Отклонена",
          "pending": "Ожидает", "success": "Успешно", "failed": "Отказ",
          "published": "Опубликован", "hidden": "Скрыт",
          "active": "Активен", "blocked": "Заблокирован", "pending_confirm": "Не подтверждён"}
BADGES = {"awaiting_payment": "wait", "pending": "wait", "sent": "wait", "pending_confirm": "wait",
          "paid": "ok", "done": "ok", "accepted": "ok", "success": "ok", "published": "ok", "active": "ok",
          "cancelled": "cancel", "hidden": "cancel", "rejected": "err", "failed": "err", "blocked": "err"}
templates.env.globals.update(days=DAYS, formats=FORMATS, roles=ROLES, labels=LABELS, badges=BADGES)


TUTOR_MENU = [("Заявки", "requests"), ("Занятия", "lessons"), ("Расписание", "schedule"),
              ("Мои услуги", "services"), ("Профиль", "profile")]
ADMIN_MENU = [("Пользователи", "users"), ("Модерация контента", "moderation"), ("Журнал модерации", "log")]


def menus(user: Optional[User], active: Optional[str]):
    """Пункты верхнего меню и бокового меню кабинета (как на макетах «Интерфейсы»)."""
    if user is None:
        return [("Поиск репетиторов", "/catalog", active == "catalog"),
                ("Вход и регистрация", "/login", active == "login")], []
    if user.role == "student":
        return [("Поиск репетиторов", "/catalog", active == "catalog"),
                ("Мои занятия", "/cabinet", active == "cabinet")], []
    items = TUTOR_MENU if user.role == "tutor" else ADMIN_MENU
    cab = [(label, "/cabinet#" + anchor, active == "cabinet" and i == 0) for i, (label, anchor) in enumerate(items)]
    if active == "cabinet":
        return cab + [("Поиск репетиторов", "/catalog", False)], cab
    return [("Поиск репетиторов", "/catalog", active == "catalog"), (ROLES[user.role], "/cabinet", False)], []


def render(request: Request, name: str, user: Optional[User], status_code: int = 200, **ctx):
    nav, side = menus(user, ctx.get("active"))
    return templates.TemplateResponse(request, name, {"user": user, "nav": nav, "side": side, **ctx},
                                      status_code=status_code)


def error(request: Request, user, code: int, title: str, text: str):
    return render(request, "error.html", user, status_code=code, code=code, title=title, text=text)


@page_router.get("/")
def home():
    return RedirectResponse(url="/catalog")


@page_router.get("/catalog")
def catalog(request: Request, subject: str = "", format: str = "", max_price: str = "", day: str = "",
            sort: str = "rating", user=Depends(optional_user), session: Session = Depends(get_session)):
    f = {"subject": subject, "format": format, "max_price": int(max_price) if max_price.isdigit() else None,
         "day": int(day) if day.isdigit() else None, "sort": sort if sort in ("rating", "price", "experience") else "rating"}
    tutors = search_profiles(session, f["subject"] or None, f["format"] or None, f["max_price"], f["day"], f["sort"])
    subjects = sorted({s.subject for s in session.exec(select(Service).where(Service.active)).all()})
    return render(request, "catalog.html", user, active="catalog", tutors=tutors, subjects=subjects, f=f)


@page_router.get("/tutor/{profile_id}")
def tutor_page(profile_id: int, request: Request, user=Depends(optional_user), session: Session = Depends(get_session)):
    p = session.get(TutorProfile, profile_id)
    if not p or p.status != "published":
        return error(request, user, 404, "Профиль недоступен", "Профиль скрыт или ещё не прошёл верификацию.")
    return render(request, "profile.html", user, active="catalog", t=profile_card(session, p, full=True))


@page_router.get("/login")
def login_page(request: Request, user=Depends(optional_user)):
    return render(request, "login.html", user, active="login")


@page_router.get("/confirm")
def confirm_page(token: str, request: Request, session: Session = Depends(get_session)):
    rec = session.exec(select(EmailConfirmation).where(EmailConfirmation.token_hash == hash_token(token))).first()
    if not rec or rec.expires_at < datetime.now():
        return error(request, None, 400, "Ссылка недействительна", "Ссылка подтверждения устарела или уже использована.")
    u = session.get(User, rec.user_id)
    u.status = "active"
    session.delete(rec); session.add(u); session.commit()
    return error(request, None, 200, "Email подтверждён", "Учётная запись активна, теперь можно войти.")


def name_of(session, user_id):
    return session.get(User, user_id).full_name


@page_router.get("/cabinet")
def cabinet(request: Request, user=Depends(optional_user), session: Session = Depends(get_session)):
    if user is None:
        return error(request, None, 401, "Требуется вход", "Личный кабинет доступен после входа в систему.")
    if user.role == "student":
        return student_cabinet(request, user, session)
    if user.role == "tutor":
        return tutor_cabinet(request, user, session)
    return admin_cabinet(request, user, session)


def student_cabinet(request, user, session):
    bookings = []
    for b in session.exec(select(Booking).where(Booking.student_id == user.id).order_by(Booking.id.desc())).all():
        req = session.get(LessonRequest, b.request_id)
        reviewed = session.exec(select(Review).where(Review.booking_id == b.id)).first() is not None
        bookings.append({**b.model_dump(), "subject": session.get(Service, req.service_id).subject,
                         "tutor": name_of(session, b.tutor_id), "reviewed": reviewed})
    requests = []
    for r in session.exec(select(LessonRequest).where(LessonRequest.student_id == user.id).order_by(LessonRequest.id.desc())).all():
        profile = session.exec(select(TutorProfile).where(TutorProfile.user_id == r.tutor_id)).first()
        booked = session.exec(select(Booking).where(Booking.request_id == r.id,
                                                    Booking.status.in_(["awaiting_payment", "paid", "done"]))).first()
        requests.append({**r.model_dump(), "subject": session.get(Service, r.service_id).subject,
                         "tutor": name_of(session, r.tutor_id), "booked": booked is not None,
                         "slots": session.exec(select(ScheduleSlot).where(ScheduleSlot.profile_id == profile.id)).all()})
    payments = session.exec(select(Payment).where(Payment.student_id == user.id).order_by(Payment.id.desc())).all()
    last = payments[0] if payments else None
    failed = last if last and last.status == "failed" else None
    notes = session.exec(select(Notification).where(Notification.recipient_id == user.id)
                         .order_by(Notification.id.desc()).limit(6)).all()
    return render(request, "student.html", user, active="cabinet", bookings=bookings, requests=requests,
                  notifications=notes, last_payment=last, failed=failed)


def tutor_cabinet(request, user, session):
    profile = session.exec(select(TutorProfile).where(TutorProfile.user_id == user.id)).first()
    reqs = []
    for r in session.exec(select(LessonRequest).where(LessonRequest.tutor_id == user.id).order_by(LessonRequest.id.desc())).all():
        s = session.get(Service, r.service_id)
        reqs.append({**r.model_dump(), "student": name_of(session, r.student_id), "subject": s.subject, "format": s.format})
    bookings = [{**b.model_dump(), "student": name_of(session, b.student_id)}
                for b in session.exec(select(Booking).where(Booking.tutor_id == user.id).order_by(Booking.id.desc())).all()]
    paid = sum(p.amount for p in session.exec(select(Payment).where(Payment.status == "success")).all()
               if session.get(Booking, p.booking_id).tutor_id == user.id)
    stats = {"done": sum(1 for b in bookings if b["status"] == "done"), "paid": paid,
             "new": sum(1 for r in reqs if r["status"] == "sent")}
    slots = session.exec(select(ScheduleSlot).where(ScheduleSlot.profile_id == profile.id)).all() if profile else []
    services = session.exec(select(Service).where(Service.profile_id == profile.id)).all() if profile else []
    return render(request, "tutor.html", user, active="cabinet", profile=profile, requests=reqs, bookings=bookings,
                  stats=stats, slots=slots, services=services)


def admin_cabinet(request, user, session):
    users = session.exec(select(User)).all()
    pending = [{**p.model_dump(), "full_name": name_of(session, p.user_id)}
               for p in session.exec(select(TutorProfile).where(TutorProfile.status == "pending")).all()]
    reviews = session.exec(select(Review).order_by(Review.id.desc())).all()
    log = session.exec(select(ModerationLog).order_by(ModerationLog.id.desc()).limit(8)).all()
    return render(request, "admin.html", user, active="cabinet", users=users, pending=pending, reviews=reviews, log=log,
                  tutors_count=sum(1 for u in users if u.role == "tutor"),
                  summary=admin_summary(admin=user, session=session))


@page_router.get("/messages/{request_id}")
def messages_page(request_id: int, request: Request, user=Depends(optional_user), session: Session = Depends(get_session)):
    if user is None:
        return error(request, None, 401, "Требуется вход", "Сообщения доступны после входа в систему.")
    req = session.get(LessonRequest, request_id)
    if not req or user.id not in (req.student_id, req.tutor_id):
        return error(request, user, 404, "Диалог недоступен", "Чат доступен только участникам заявки.")
    d = session.exec(select(Dialog).where(Dialog.request_id == req.id)).first()
    msgs = session.exec(select(Message).where(Message.dialog_id == d.id).order_by(Message.id)).all() if d else []
    other = name_of(session, req.tutor_id if user.id == req.student_id else req.student_id)
    return render(request, "messages.html", user, active="other", req=req, messages=msgs, other=other)


@page_router.get("/pay/{gateway_id}")
def gateway_page(gateway_id: str, request: Request, user=Depends(optional_user), session: Session = Depends(get_session)):
    p = session.exec(select(Payment).where(Payment.gateway_id == gateway_id)).first()
    if not p:
        return error(request, user, 404, "Платёж не найден", "Ссылка на оплату недействительна.")
    return render(request, "gateway.html", user, active="other", payment=p, event_id="evt-" + secrets.token_hex(4))
