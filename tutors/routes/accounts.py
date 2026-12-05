# К1. Учётные записи (UC-1 Регистрация и аутентификация)
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlmodel import Session, select
from database.connection import get_session
from models.users import (User, AuthSession, EmailConfirmation, PasswordReset,
                          RegisterIn, LoginIn, TokenIn, RefreshIn, ForgotIn, ResetIn)
from services.auth import (hash_password, verify_password, hash_token, new_token, create_session,
                           current_user, ACCESS_TTL, _token_from_request)
from services.notify import notify
from fastapi import Request

account_router = APIRouter(tags=["К1. Учётные записи"])


@account_router.post("/register", status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, session: Session = Depends(get_session)) -> dict:
    if session.exec(select(User).where(User.email == data.email)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="Email уже зарегистрирован, воспользуйтесь восстановлением пароля")
    user = User(full_name=data.full_name, email=data.email, password_hash=hash_password(data.password),
                role=data.role, status="pending_confirm")
    session.add(user); session.commit(); session.refresh(user)
    token = new_token()
    session.add(EmailConfirmation(user_id=user.id, token_hash=hash_token(token),
                                  expires_at=datetime.now() + timedelta(days=1)))
    notify(session, user.id, "confirm_email", f"Подтвердите email: /confirm?token={token}")
    session.commit()
    # учебная версия: письмо не отправляется, токен подтверждения возвращается в ответе
    return {"message": "Регистрация выполнена, подтвердите email", "id": user.id, "confirm_token": token}


@account_router.post("/confirm-email")
def confirm_email(data: TokenIn, session: Session = Depends(get_session)) -> dict:
    rec = session.exec(select(EmailConfirmation).where(EmailConfirmation.token_hash == hash_token(data.token))).first()
    if not rec or rec.expires_at < datetime.now():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Ссылка подтверждения недействительна")
    user = session.get(User, rec.user_id)
    user.status = "active"
    session.delete(rec); session.add(user); session.commit()
    return {"message": "Email подтверждён", "status": user.status}


@account_router.post("/login")
def login(data: LoginIn, response: Response, session: Session = Depends(get_session)) -> dict:
    user = session.exec(select(User).where(User.email == data.email)).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный email или пароль")
    if user.status == "blocked":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Учётная запись заблокирована")
    if user.status != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Email не подтверждён")
    tokens = create_session(session, user)
    response.set_cookie("access_token", tokens["access_token"], httponly=True, samesite="lax")
    return {"message": "Вход выполнен", **tokens}


@account_router.post("/refresh")
def refresh(data: RefreshIn, response: Response, session: Session = Depends(get_session)) -> dict:
    auth = session.exec(select(AuthSession).where(AuthSession.refresh_hash == hash_token(data.refresh_token))).first()
    if not auth or auth.refresh_expires_at < datetime.now():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Токен обновления недействителен")
    access = new_token()
    auth.token_hash = hash_token(access)
    auth.expires_at = datetime.now() + ACCESS_TTL
    session.add(auth); session.commit()
    response.set_cookie("access_token", access, httponly=True, samesite="lax")
    return {"access_token": access}


@account_router.post("/logout")
def logout(request: Request, response: Response, user: User = Depends(current_user),
           session: Session = Depends(get_session)) -> dict:
    token = _token_from_request(request)
    auth = session.exec(select(AuthSession).where(AuthSession.token_hash == hash_token(token))).first()
    if auth:
        session.delete(auth); session.commit()
    response.delete_cookie("access_token")
    return {"message": "Сессия завершена"}


@account_router.get("/me")
def me(user: User = Depends(current_user)) -> dict:
    return {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role, "status": user.status}


@account_router.post("/password/forgot")
def forgot(data: ForgotIn, session: Session = Depends(get_session)) -> dict:
    user = session.exec(select(User).where(User.email == data.email)).first()
    result = {"message": "Если email зарегистрирован, письмо для восстановления отправлено"}
    if user:
        token = new_token()
        session.add(PasswordReset(user_id=user.id, token_hash=hash_token(token),
                                  expires_at=datetime.now() + timedelta(hours=1)))
        notify(session, user.id, "password_reset", f"Восстановление пароля: /reset?token={token}")
        session.commit()
        result["reset_token"] = token  # учебная версия
    return result


@account_router.post("/password/reset")
def reset(data: ResetIn, session: Session = Depends(get_session)) -> dict:
    rec = session.exec(select(PasswordReset).where(PasswordReset.token_hash == hash_token(data.token))).first()
    if not rec or rec.used or rec.expires_at < datetime.now():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Ссылка восстановления недействительна")
    user = session.get(User, rec.user_id)
    user.password_hash = hash_password(data.new_password)
    rec.used = True
    session.add(user); session.add(rec); session.commit()
    return {"message": "Пароль изменён"}
