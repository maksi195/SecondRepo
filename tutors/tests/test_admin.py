# К6. Администрирование (UC-9)
from tests.conftest import check, login


def test_users_and_block(client, A, S):
    check(client, "Список пользователей", "GET", "/api/admin/users", 200, A, has=lambda b: len(b) == 3)
    check(client, "Ученику запрещён список пользователей", "GET", "/api/admin/users", 403, S)
    check(client, "Блокировка учётной записи", "POST", "/api/admin/users/2/block", 200, A, has=lambda b: b["status"] == "blocked")
    check(client, "Вход заблокированного пользователя", "POST", "/api/auth/login", 403, None,
          {"email": "student@tutors.ru", "password": "student123"})
    check(client, "Повторная блокировка", "POST", "/api/admin/users/2/block", 409, A)
    check(client, "Разблокировка учётной записи", "POST", "/api/admin/users/2/unblock", 200, A, has=lambda b: b["status"] == "active")
    check(client, "Блокировка несуществующего пользователя", "POST", "/api/admin/users/99/block", 404, A)


def test_verify_profile(client, A):
    r = client.post("/api/auth/register", json={"full_name": "Орлова Мария", "email": "orlova@mail.ru",
                                                "password": "123456", "role": "tutor"}).json()
    client.post("/api/auth/confirm-email", json={"token": r["confirm_token"]})
    h = login(client, "orlova@mail.ru", "123456")
    client.put("/api/catalog/my-profile", headers=h, json={"description": "Химия", "photo": "", "experience_years": 4})
    client.post("/api/catalog/my-profile/services", headers=h, json={"subject": "Химия", "format": "online", "price": 1100})
    client.post("/api/catalog/my-profile/slots", headers=h, json={"day_of_week": 5, "time_from": "12:00", "time_to": "14:00"})
    check(client, "Очередь профилей на верификацию", "GET", "/api/admin/profiles/pending", 200, A, has=lambda b: len(b) == 1)
    check(client, "Верификация профиля: публикация", "POST", "/api/admin/profiles/2/verify", 200, A,
          {"decision": "publish"}, has=lambda b: b["status"] == "published")
    check(client, "Опубликованный профиль появился в каталоге", "GET", "/api/catalog/tutors?subject=Химия", 200,
          has=lambda b: len(b["items"]) == 1)
    check(client, "Повторная верификация", "POST", "/api/admin/profiles/2/verify", 409, A, {"decision": "hide"})
    check(client, "Репетитору запрещена очередь модерации", "GET", "/api/admin/profiles/pending", 403, h)


def test_hide_content(client, A):
    check(client, "Скрытие услуги", "POST", "/api/admin/service/3/hide", 200, A)
    check(client, "Скрытие профиля", "POST", "/api/admin/profile/2/hide", 200, A)
    check(client, "Скрытый профиль недоступен", "GET", "/api/catalog/tutors/2", 404)
    check(client, "Скрытие несуществующего отзыва", "POST", "/api/admin/review/99/hide", 404, A)
    check(client, "Недопустимый тип объекта", "POST", "/api/admin/user/1/hide", 422, A)


def test_permissions_summary_log(client, A):
    check(client, "Сводка по пользователям, занятиям и оплатам", "GET", "/api/admin/summary", 200, A,
          has=lambda b: b["users"] == 4)
    check(client, "Журнал модерации", "GET", "/api/admin/log", 200, A, has=lambda b: len(b) >= 5)
    check(client, "Отзыв права на отчёты", "PUT", "/api/admin/permissions", 200, A,
          {"user_id": 1, "right": "reports", "allowed": False})
    check(client, "Операция без права доступа", "GET", "/api/admin/summary", 403, A)
    check(client, "Возврат права на отчёты", "PUT", "/api/admin/permissions", 200, A,
          {"user_id": 1, "right": "reports", "allowed": True})
    check(client, "Права для не-администратора", "PUT", "/api/admin/permissions", 404, A,
          {"user_id": 2, "right": "reports", "allowed": True})
