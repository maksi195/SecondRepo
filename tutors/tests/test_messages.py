# К5. Сообщения и отзывы (UC-7, UC-8) и уведомления
from tests.conftest import check
from tests.helpers import booking, pay


def test_messages(client, S, T, A):
    rid, _ = booking(client, S, T)
    check(client, "Ученик отправляет сообщение", "POST", f"/api/requests/{rid}/messages", 201, S, {"text": "Здравствуйте!"})
    check(client, "Репетитор отвечает", "POST", f"/api/requests/{rid}/messages", 201, T, {"text": "Добрый день!"})
    check(client, "Чат показывает историю", "GET", f"/api/requests/{rid}/messages", 200, S, has=lambda b: len(b) == 2)
    check(client, "Пустое сообщение не принимается", "POST", f"/api/requests/{rid}/messages", 422, S, {"text": "   "})
    check(client, "Сообщение с запрещённым содержимым", "POST", f"/api/requests/{rid}/messages", 400, S,
          {"text": "Лучшее казино"})
    check(client, "Чат недоступен постороннему", "GET", f"/api/requests/{rid}/messages", 403, A)
    check(client, "Чат несуществующей заявки", "GET", "/api/requests/99/messages", 404, S)


def test_reviews(client, S, T):
    _, bid = booking(client, S, T, date="2026-12-21")
    check(client, "Отзыв до проведения занятия", "POST", "/api/reviews/", 409, S, {"booking_id": bid, "rating": 5, "text": "x"})
    pay(client, S, bid, "evt-rev-1")
    client.post(f"/api/bookings/{bid}/complete", headers=T)
    check(client, "Ученик оставляет отзыв", "POST", "/api/reviews/", 201, S,
          {"booking_id": bid, "rating": 4, "text": "Понятно объясняет"}, has=lambda b: b["status"] == "published")
    check(client, "Рейтинг в каталоге пересчитан", "GET", "/api/catalog/tutors/1", 200,
          has=lambda b: b["rating_avg"] == 4.0 and b["reviews_count"] == 1)
    check(client, "Повторный отзыв по той же брони", "POST", "/api/reviews/", 409, S,
          {"booking_id": bid, "rating": 5, "text": "Ещё раз"})
    check(client, "Оценка вне диапазона 1–5", "POST", "/api/reviews/", 422, S, {"booking_id": bid, "rating": 7, "text": "x"})
    check(client, "Репетитору запрещено оставлять отзыв", "POST", "/api/reviews/", 403, T,
          {"booking_id": bid, "rating": 5, "text": "x"})


def test_notifications(client, S):
    check(client, "Уведомления ученика", "GET", "/api/notifications/", 200, S, has=lambda b: len(b) >= 3)
    check(client, "Гостю запрещены уведомления", "GET", "/api/notifications/", 401)
