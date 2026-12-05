# Веб-интерфейс: страницы Jinja2 с данными из SQLite (ПР10)
from tests.conftest import check


def test_public_pages(client):
    check(client, "Открытие каталога", "GET", "/catalog", 200, has="Смирнова Анна")
    check(client, "Каталог с фильтром", "GET", "/catalog?subject=Физика&format=offline", 200, has="Найдено репетиторов: 1")
    check(client, "Открытие профиля репетитора", "GET", "/tutor/1", 200, has="Расписание доступности")
    check(client, "Профиль недоступен", "GET", "/tutor/99", 404, has="Профиль недоступен")
    check(client, "Страница входа и регистрации", "GET", "/login", 200, has="Регистрация")
    check(client, "Открытие Swagger UI", "GET", "/docs", 200, has="swagger")


def test_cabinets(client, S, T, A):
    check(client, "Кабинет гостю недоступен", "GET", "/cabinet", 401, has="Требуется вход")
    check(client, "Кабинет ученика", "GET", "/cabinet", 200, S, has="Мои бронирования")
    check(client, "Кабинет репетитора", "GET", "/cabinet", 200, T, has="Входящие заявки")
    check(client, "Кабинет администратора", "GET", "/cabinet", 200, A, has="Верификация профилей")
