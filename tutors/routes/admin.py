# К6. Администрирование (UC-9 Модерация пользователей и контента)
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select, func
from database.connection import get_session
from models.users import User
from models.catalog import TutorProfile, Service
from models.bookings import Booking
from models.payments import Payment
from models.messages import Review
from models.admin import ModerationLog, Permission, VerifyIn, PermissionIn
from services.auth import require_right
from services.notify import notify
from routes.messages import recalc_rating

admin_router = APIRouter(tags=["К6. Администрирование"])


def log(session: Session, admin: User, obj: str, obj_id: int, action: str, reason: str = ""):
    session.add(ModerationLog(admin_id=admin.id, object_type=obj, object_id=obj_id, action=action, reason=reason))


@admin_router.get("/users")
def users(admin: User = Depends(require_right("users")), session: Session = Depends(get_session)) -> list:
    return [{"id": u.id, "full_name": u.full_name, "email": u.email, "role": u.role, "status": u.status}
            for u in session.exec(select(User)).all()]


def set_status(session: Session, admin: User, user_id: int, new: str, need: str) -> dict:
    u = session.get(User, user_id)
    if not u:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")
    if u.status != need or u.id == admin.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Действие недоступно для текущего статуса")
    u.status = new
    log(session, admin, "user", u.id, "block" if new == "blocked" else "unblock")
    session.add(u); session.commit()
    return {"message": "Статус изменён", "id": u.id, "status": u.status}


@admin_router.post("/users/{user_id}/block")
def block(user_id: int, admin: User = Depends(require_right("users")), session: Session = Depends(get_session)) -> dict:
    return set_status(session, admin, user_id, "blocked", "active")


@admin_router.post("/users/{user_id}/unblock")
def unblock(user_id: int, admin: User = Depends(require_right("users")), session: Session = Depends(get_session)) -> dict:
    return set_status(session, admin, user_id, "active", "blocked")


@admin_router.get("/profiles/pending")
def pending_profiles(admin: User = Depends(require_right("content")), session: Session = Depends(get_session)) -> list:
    return [p.model_dump() for p in session.exec(select(TutorProfile).where(TutorProfile.status == "pending")).all()]


@admin_router.post("/profiles/{profile_id}/verify")
def verify(profile_id: int, data: VerifyIn, admin: User = Depends(require_right("content")),
           session: Session = Depends(get_session)) -> dict:
    p = session.get(TutorProfile, profile_id)
    if not p:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Профиль не найден")
    if p.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Профиль не ожидает верификации")
    p.status = "published" if data.decision == "publish" else "hidden"
    log(session, admin, "profile", p.id, data.decision, data.reason)
    notify(session, p.user_id, "profile_verified", f"Решение по профилю: {p.status}")
    session.add(p); session.commit()
    return {"message": "Решение сохранено", "id": p.id, "status": p.status}


MODELS = {"profile": TutorProfile, "service": Service, "review": Review}


@admin_router.post("/{object_type}/{object_id}/hide")
def hide(object_type: Literal["profile", "service", "review"], object_id: int,
         admin: User = Depends(require_right("content")), session: Session = Depends(get_session)) -> dict:
    obj = session.get(MODELS[object_type], object_id)
    if not obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Объект не найден")
    if object_type == "service":
        obj.active = False
    else:
        obj.status = "hidden"
    session.add(obj)
    if object_type == "review":
        session.commit(); recalc_rating(session, obj.tutor_id)
    log(session, admin, object_type, object_id, "hide")
    session.commit()
    return {"message": "Объект скрыт", "type": object_type, "id": object_id}


@admin_router.put("/permissions")
def set_permission(data: PermissionIn, admin: User = Depends(require_right("permissions")),
                   session: Session = Depends(get_session)) -> dict:
    u = session.get(User, data.user_id)
    if not u or u.role != "admin":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Администратор не найден")
    perm = session.exec(select(Permission).where(Permission.user_id == u.id, Permission.right == data.right)).first()
    perm = perm or Permission(user_id=u.id, right=data.right)
    perm.allowed = data.allowed
    log(session, admin, "permission", u.id, f"{data.right}={data.allowed}")
    session.add(perm); session.commit()
    return {"message": "Права обновлены", "user_id": u.id, "right": data.right, "allowed": data.allowed}


@admin_router.get("/summary")
def summary(admin: User = Depends(require_right("reports")), session: Session = Depends(get_session)) -> dict:
    return {
        "users": session.exec(select(func.count()).select_from(User)).one(),
        "lessons_done": session.exec(select(func.count()).select_from(Booking).where(Booking.status == "done")).one(),
        "payments_sum": session.exec(select(func.coalesce(func.sum(Payment.amount), 0))
                                     .where(Payment.status == "success")).one(),
    }


@admin_router.get("/log")
def moderation_log(admin: User = Depends(require_right("reports")), session: Session = Depends(get_session)) -> list:
    return [r.model_dump() for r in session.exec(select(ModerationLog).order_by(ModerationLog.id.desc())).all()]
