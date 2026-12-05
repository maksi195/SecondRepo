# К2. Каталог репетиторов (UC-2 Поиск и просмотр профиля, UC-3 Управление профилем, услугами и расписанием)
from typing import Optional, Literal
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from database.connection import get_session
from models.users import User
from models.catalog import TutorProfile, Service, ScheduleSlot, ProfileIn, ServiceIn, SlotIn
from models.bookings import Booking
from models.messages import Review
from services.auth import require_role

catalog_router = APIRouter(tags=["К2. Каталог репетиторов"])


def profile_card(session: Session, p: TutorProfile, full: bool = False) -> dict:
    user = session.get(User, p.user_id)
    services = session.exec(select(Service).where(Service.profile_id == p.id)).all()
    slots = session.exec(select(ScheduleSlot).where(ScheduleSlot.profile_id == p.id)).all()
    card = {"id": p.id, "tutor_id": p.user_id, "full_name": user.full_name, "description": p.description,
            "photo": p.photo, "experience_years": p.experience_years, "rating_avg": p.rating_avg,
            "reviews_count": p.reviews_count, "status": p.status,
            "services": [s.model_dump() for s in services if s.active or full],
            "slots": [{"id": s.id, "day_of_week": s.day_of_week, "time_from": s.time_from.strftime("%H:%M"),
                       "time_to": s.time_to.strftime("%H:%M")} for s in slots]}
    if full:
        reviews = session.exec(select(Review).where(Review.tutor_id == p.user_id, Review.status == "published")).all()
        card["reviews"] = [{"rating": r.rating, "text": r.text, "student": session.get(User, r.student_id).full_name}
                           for r in reviews]
    return card


def search_profiles(session: Session, subject: Optional[str] = None, format: Optional[str] = None,
                    max_price: Optional[int] = None, day: Optional[int] = None, sort: str = "rating") -> list:
    result = []
    for p in session.exec(select(TutorProfile).where(TutorProfile.status == "published")).all():
        owner = session.get(User, p.user_id)
        if owner.status != "active":
            continue
        services = [s for s in session.exec(select(Service).where(Service.profile_id == p.id, Service.active)).all()
                    if (not subject or s.subject.lower() == subject.lower())
                    and (not format or s.format == format)
                    and (max_price is None or s.price <= max_price)]
        slots = session.exec(select(ScheduleSlot).where(ScheduleSlot.profile_id == p.id)).all()
        if day is not None:
            slots = [s for s in slots if s.day_of_week == day]
        if services and slots:
            card = profile_card(session, p)
            card["min_price"] = min(s.price for s in services)
            result.append(card)
    keys = {"rating": lambda c: -c["rating_avg"], "price": lambda c: c["min_price"],
            "experience": lambda c: -c["experience_years"]}
    return sorted(result, key=keys[sort])


@catalog_router.get("/tutors")
def search(subject: Optional[str] = None, format: Optional[Literal["online", "offline"]] = None,
           max_price: Optional[int] = None, day: Optional[int] = None,
           sort: Literal["rating", "price", "experience"] = "rating",
           session: Session = Depends(get_session)) -> dict:
    found = search_profiles(session, subject, format, max_price, day, sort)
    if not found:
        return {"items": [], "message": "Совпадений нет, расширьте критерии поиска"}
    return {"items": found}


@catalog_router.get("/tutors/{profile_id}")
def tutor_profile(profile_id: int, session: Session = Depends(get_session)) -> dict:
    p = session.get(TutorProfile, profile_id)
    if not p or p.status != "published":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Профиль недоступен")
    return profile_card(session, p, full=True)


def my_profile_or_404(session: Session, user: User) -> TutorProfile:
    p = session.exec(select(TutorProfile).where(TutorProfile.user_id == user.id)).first()
    if not p:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Профиль ещё не создан")
    return p


@catalog_router.get("/my-profile")
def get_my_profile(user: User = Depends(require_role("tutor")), session: Session = Depends(get_session)) -> dict:
    return profile_card(session, my_profile_or_404(session, user), full=True)


@catalog_router.put("/my-profile")
def save_my_profile(data: ProfileIn, user: User = Depends(require_role("tutor")),
                    session: Session = Depends(get_session)) -> dict:
    p = session.exec(select(TutorProfile).where(TutorProfile.user_id == user.id)).first()
    if p is None:
        p = TutorProfile(user_id=user.id, status="pending")  # новый профиль ожидает верификации
    p.description, p.photo, p.experience_years = data.description, data.photo, data.experience_years
    session.add(p); session.commit(); session.refresh(p)
    return {"message": "Профиль сохранён", "id": p.id, "status": p.status}


@catalog_router.post("/my-profile/services", status_code=status.HTTP_201_CREATED)
def add_service(data: ServiceIn, user: User = Depends(require_role("tutor")),
                session: Session = Depends(get_session)) -> dict:
    p = my_profile_or_404(session, user)
    s = Service(profile_id=p.id, **data.model_dump())
    session.add(s); session.commit(); session.refresh(s)
    return {"message": "Услуга добавлена", "id": s.id}


@catalog_router.put("/my-profile/services/{service_id}")
def edit_service(service_id: int, data: ServiceIn, user: User = Depends(require_role("tutor")),
                 session: Session = Depends(get_session)) -> dict:
    p = my_profile_or_404(session, user)
    s = session.get(Service, service_id)
    if not s or s.profile_id != p.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Услуга не найдена")
    for k, v in data.model_dump().items():
        setattr(s, k, v)
    session.add(s); session.commit()
    return {"message": "Услуга изменена", "id": s.id}


@catalog_router.post("/my-profile/slots", status_code=status.HTTP_201_CREATED)
def add_slot(data: SlotIn, user: User = Depends(require_role("tutor")),
             session: Session = Depends(get_session)) -> dict:
    p = my_profile_or_404(session, user)
    s = ScheduleSlot(profile_id=p.id, **data.model_dump())
    session.add(s); session.commit(); session.refresh(s)
    return {"message": "Слот добавлен", "id": s.id}


@catalog_router.delete("/my-profile/slots/{slot_id}")
def delete_slot(slot_id: int, user: User = Depends(require_role("tutor")),
                session: Session = Depends(get_session)) -> dict:
    p = my_profile_or_404(session, user)
    s = session.get(ScheduleSlot, slot_id)
    if not s or s.profile_id != p.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Слот не найден")
    active = session.exec(select(Booking).where(Booking.slot_id == slot_id,
                                                Booking.status.in_(["awaiting_payment", "paid"]))).first()
    if active:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Слот занят действующей бронью")
    session.delete(s); session.commit()
    return {"message": "Слот удалён", "id": slot_id}
