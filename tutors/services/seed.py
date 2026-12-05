# Демонстрационные данные при первом запуске
from datetime import time
from sqlmodel import Session, select
from database.connection import engine_url
from models.users import User
from models.catalog import TutorProfile, Service, ScheduleSlot
from models.admin import Permission
from services.auth import hash_password

DEMO = [
    ("Администратор Системы", "admin@tutors.ru", "admin123", "admin"),
    ("Петров Пётр", "student@tutors.ru", "student123", "student"),
    ("Смирнова Анна", "tutor@tutors.ru", "tutor123", "tutor"),
]


def seed():
    with Session(engine_url) as s:
        if s.exec(select(User)).first():
            return
        users = {}
        for name, email, pwd, role in DEMO:
            u = User(full_name=name, email=email, password_hash=hash_password(pwd), role=role, status="active")
            s.add(u); s.commit(); s.refresh(u)
            users[role] = u
        for right in ("users", "content", "permissions", "reports"):
            s.add(Permission(user_id=users["admin"].id, right=right, allowed=True))
        p = TutorProfile(user_id=users["tutor"].id, description="Математика и физика, подготовка к ЕГЭ",
                         photo="anna.jpg", experience_years=6, status="published")
        s.add(p); s.commit(); s.refresh(p)
        s.add(Service(profile_id=p.id, subject="Математика", format="online", price=1500))
        s.add(Service(profile_id=p.id, subject="Физика", format="offline", price=1800))
        s.add(ScheduleSlot(profile_id=p.id, day_of_week=0, time_from=time(18), time_to=time(19)))
        s.add(ScheduleSlot(profile_id=p.id, day_of_week=2, time_from=time(17), time_to=time(18)))
        s.commit()
