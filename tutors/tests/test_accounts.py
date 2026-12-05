# К1. Учётные записи (UC-1)
from tests.conftest import check


def test_login_roles(client):
    for email, pwd, role in [("student@tutors.ru", "student123", "student"), ("tutor@tutors.ru", "tutor123", "tutor"),
                             ("admin@tutors.ru", "admin123", "admin")]:
        check(client, f"Успешный вход: {role}", "POST", "/api/auth/login", 200, None,
              {"email": email, "password": pwd}, has=lambda b, r=role: b["role"] == r)


def test_me(client, S):
    check(client, "Просмотр текущей учётной записи", "GET", "/api/auth/me", 200, S, has=lambda b: b["role"] == "student")


def test_login_wrong_password(client):
    check(client, "Вход с неверным паролем", "POST", "/api/auth/login", 401, None,
          {"email": "student@tutors.ru", "password": "wrong"})


def test_me_guest(client):
    check(client, "Гостю запрещён доступ к учётной записи", "GET", "/api/auth/me", 401)


def test_register_confirm_login(client):
    body = check(client, "Регистрация нового ученика", "POST", "/api/auth/register", 201, None,
                 {"full_name": "Сидоров Олег", "email": "sidorov@mail.ru", "password": "123456", "role": "student"})
    check(client, "Вход без подтверждения email", "POST", "/api/auth/login", 403, None,
          {"email": "sidorov@mail.ru", "password": "123456"})
    check(client, "Подтверждение email по ссылке", "POST", "/api/auth/confirm-email", 200, None,
          {"token": body["confirm_token"]}, has=lambda b: b["status"] == "active")
    check(client, "Вход после подтверждения", "POST", "/api/auth/login", 200, None,
          {"email": "sidorov@mail.ru", "password": "123456"})


def test_register_duplicate(client):
    check(client, "Повторная регистрация того же email", "POST", "/api/auth/register", 409, None,
          {"full_name": "Петров Пётр", "email": "student@tutors.ru", "password": "123456", "role": "student"})


def test_register_invalid(client):
    check(client, "Регистрация с некорректным email", "POST", "/api/auth/register", 422, None,
          {"full_name": "Тест", "email": "not-email", "password": "123456", "role": "student"})
    check(client, "Регистрация с ролью администратора запрещена", "POST", "/api/auth/register", 422, None,
          {"full_name": "Тест", "email": "adm@mail.ru", "password": "123456", "role": "admin"})


def test_confirm_bad_token(client):
    check(client, "Подтверждение по недействительной ссылке", "POST", "/api/auth/confirm-email", 400, None, {"token": "bad"})


def test_refresh_and_logout(client):
    r = client.post("/api/auth/login", json={"email": "tutor@tutors.ru", "password": "tutor123"}).json()
    client.cookies.clear()
    new = check(client, "Обновление токена доступа", "POST", "/api/auth/refresh", 200, None,
                {"refresh_token": r["refresh_token"]})
    h = {"Authorization": "Bearer " + new["access_token"]}
    check(client, "Новый токен действует", "GET", "/api/auth/me", 200, h)
    check(client, "Выход из системы", "POST", "/api/auth/logout", 200, h)
    check(client, "После выхода сессия недействительна", "GET", "/api/auth/me", 401, h)
    check(client, "Недействительный токен обновления", "POST", "/api/auth/refresh", 401, None, {"refresh_token": "bad"})


def test_password_reset(client):
    body = check(client, "Запрос восстановления пароля", "POST", "/api/auth/password/forgot", 200, None,
                 {"email": "sidorov@mail.ru"})
    check(client, "Смена пароля по ссылке", "POST", "/api/auth/password/reset", 200, None,
          {"token": body["reset_token"], "new_password": "654321"})
    check(client, "Повторное использование ссылки", "POST", "/api/auth/password/reset", 400, None,
          {"token": body["reset_token"], "new_password": "111111"})
    check(client, "Вход с новым паролем", "POST", "/api/auth/login", 200, None,
          {"email": "sidorov@mail.ru", "password": "654321"})
