# К2. Каталог репетиторов (UC-2, UC-3)
from tests.conftest import check


def test_search(client):
    check(client, "Поиск по предмету без авторизации", "GET", "/api/catalog/tutors?subject=Математика", 200,
          has=lambda b: len(b["items"]) == 1)
    check(client, "Фильтр по формату и цене", "GET", "/api/catalog/tutors?format=offline&max_price=2000", 200,
          has=lambda b: b["items"][0]["full_name"] == "Смирнова Анна")
    check(client, "Поиск без совпадений", "GET", "/api/catalog/tutors?subject=Химия", 200, has=lambda b: b["items"] == [])
    check(client, "Некорректная сортировка", "GET", "/api/catalog/tutors?sort=name", 422)


def test_profile_view(client):
    check(client, "Просмотр профиля репетитора", "GET", "/api/catalog/tutors/1", 200, has=lambda b: len(b["services"]) == 2)
    check(client, "Просмотр несуществующего профиля", "GET", "/api/catalog/tutors/99", 404)


def test_my_profile(client, T, S):
    check(client, "Репетитор открывает свой профиль", "GET", "/api/catalog/my-profile", 200, T)
    check(client, "Ученику запрещён просмотр анкеты репетитора", "GET", "/api/catalog/my-profile", 403, S)
    check(client, "Изменение профиля репетитора", "PUT", "/api/catalog/my-profile", 200, T,
          {"description": "Математика, ЕГЭ и ОГЭ", "photo": "anna.jpg", "experience_years": 7},
          has=lambda b: b["status"] == "published")
    check(client, "Ученику запрещено изменять анкету", "PUT", "/api/catalog/my-profile", 403, S,
          {"description": "x", "photo": "", "experience_years": 1})


def test_services(client, T):
    sid = check(client, "Добавление услуги", "POST", "/api/catalog/my-profile/services", 201, T,
                {"subject": "Информатика", "format": "online", "price": 1300, "active": True})["id"]
    check(client, "Изменение услуги", "PUT", f"/api/catalog/my-profile/services/{sid}", 200, T,
          {"subject": "Информатика", "format": "online", "price": 1400, "active": True})
    check(client, "Услуга с неположительной ценой", "POST", "/api/catalog/my-profile/services", 422, T,
          {"subject": "Химия", "format": "online", "price": 0, "active": True})
    check(client, "Изменение чужой или несуществующей услуги", "PUT", "/api/catalog/my-profile/services/99", 404, T,
          {"subject": "Химия", "format": "online", "price": 100, "active": True})


def test_slots(client, T):
    sid = check(client, "Добавление слота расписания", "POST", "/api/catalog/my-profile/slots", 201, T,
                {"day_of_week": 4, "time_from": "16:00", "time_to": "17:00"})["id"]
    check(client, "Слот с неверным интервалом времени", "POST", "/api/catalog/my-profile/slots", 422, T,
          {"day_of_week": 4, "time_from": "17:00", "time_to": "16:00"})
    check(client, "Удаление свободного слота", "DELETE", f"/api/catalog/my-profile/slots/{sid}", 200, T)
    check(client, "Удаление несуществующего слота", "DELETE", "/api/catalog/my-profile/slots/99", 404, T)


def test_new_tutor_profile_pending(client):
    r = client.post("/api/auth/register", json={"full_name": "Кузнецов Павел", "email": "kuz@mail.ru",
                                                "password": "123456", "role": "tutor"}).json()
    client.post("/api/auth/confirm-email", json={"token": r["confirm_token"]})
    tok = client.post("/api/auth/login", json={"email": "kuz@mail.ru", "password": "123456"}).json()["access_token"]
    client.cookies.clear()
    h = {"Authorization": "Bearer " + tok}
    check(client, "Профиль ещё не создан", "GET", "/api/catalog/my-profile", 404, h)
    check(client, "Новый профиль ожидает верификации", "PUT", "/api/catalog/my-profile", 200, h,
          {"description": "Физика", "photo": "", "experience_years": 2}, has=lambda b: b["status"] == "pending")
    check(client, "Неверифицированный профиль недоступен в каталоге", "GET", "/api/catalog/tutors/2", 404)
