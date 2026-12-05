# Хеширование паролей, токены и проверка прав (К1, К6)
import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Optional
from fastapi import Depends, HTTPException, Request, status
from sqlmodel import Session, select
from database.connection import get_session
from models.users import User, AuthSession
from models.admin import Permission

ACCESS_TTL = timedelta(hours=1)
REFRESH_TTL = timedelta(days=7)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$", 1)
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return secrets.compare_digest(check, digest)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def create_session(session: Session, user: User) -> dict:
    access, refresh = new_token(), new_token()
    now = datetime.now()
    session.add(AuthSession(user_id=user.id, token_hash=hash_token(access), refresh_hash=hash_token(refresh),
                            expires_at=now + ACCESS_TTL, refresh_expires_at=now + REFRESH_TTL))
    session.commit()
    return {"access_token": access, "refresh_token": refresh, "role": user.role, "user_id": user.id}


def _token_from_request(request: Request) -> Optional[str]:
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:]
    return request.cookies.get("access_token")


def optional_user(request: Request, session: Session = Depends(get_session)) -> Optional[User]:
    token = _token_from_request(request)
    if not token:
        return None
    auth = session.exec(select(AuthSession).where(AuthSession.token_hash == hash_token(token))).first()
    if not auth or auth.expires_at < datetime.now():
        return None
    user = session.get(User, auth.user_id)
    if not user or user.status != "active":
        return None
    return user


def current_user(user: Optional[User] = Depends(optional_user)) -> User:
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Требуется вход в систему")
    return user


def require_role(*roles: str):
    def checker(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Недостаточно прав для действия")
        return user
    return checker


def require_right(right: str):
    def checker(user: User = Depends(require_role("admin")), session: Session = Depends(get_session)) -> User:
        perm = session.exec(select(Permission).where(Permission.user_id == user.id,
                                                     Permission.right == right)).first()
        if not perm or not perm.allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Нет права на операцию: " + right)
        return user
    return checker
