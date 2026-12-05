# К3. Заявки и бронирование (UC-4, UC-5)
from tests.conftest import check
from tests.helpers import new_request, booking, pay, MONDAY


def test_request_flow(client, S, T):
    rid = new_request(client, S)
    check(client, "Ученик видит свои заявки", "GET", "/api/requests/", 200, S, has=lambda b: len(b) == 1)
    check(client, "Репетитор видит входящие заявки", "GET", "/api/requests/", 200, T, has=lambda b: len(b) == 1)
    check(client, "Ученику запрещено принимать заявку", "POST", f"/api/requests/{rid}/accept", 403, S)
    check(client, "Репетитор отклоняет заявку", "POST", f"/api/requests/{rid}/reject", 200, T,
          has=lambda b: b["status"] == "rejected")
    check(client, "Повторная обработка заявки", "POST", f"/api/requests/{rid}/accept", 409, T)
    check(client, "Бронь по отклонённой заявке", "POST", "/api/bookings/", 409, S,
          {"request_id": rid, "slot_id": 1, "lesson_date": MONDAY})


def test_request_errors(client, S, T):
    check(client, "Репетитору запрещено отправлять заявку", "POST", "/api/requests/", 403, T,
          {"service_id": 1, "desired_at": MONDAY + "T18:00:00"})
    check(client, "Заявка без даты и времени", "POST", "/api/requests/", 422, S, {"service_id": 1})
    check(client, "Заявка на несуществующую услугу", "POST", "/api/requests/", 404, S,
          {"service_id": 99, "desired_at": MONDAY + "T18:00:00"})
    check(client, "Гостю запрещён список заявок", "GET", "/api/requests/", 401)


def test_booking_flow(client, S, T):
    rid, bid = booking(client, S, T)
    check(client, "Ученик видит свои брони", "GET", "/api/bookings/", 200, S, has=lambda b: b[0]["status"] == "awaiting_payment")
    check(client, "Повторная бронь по той же заявке", "POST", "/api/bookings/", 409, S,
          {"request_id": rid, "slot_id": 1, "lesson_date": MONDAY})
    check(client, "Неоплаченное занятие подтвердить нельзя", "POST", f"/api/bookings/{bid}/complete", 409, T)
    # слот занят этой бронью
    rid2 = new_request(client, S, "Второе занятие")
    client.post(f"/api/requests/{rid2}/accept", headers=T)
    check(client, "Бронирование занятого слота", "POST", "/api/bookings/", 409, S,
          {"request_id": rid2, "slot_id": 1, "lesson_date": MONDAY})
    check(client, "Дата вне расписания репетитора", "POST", "/api/bookings/", 422, S,
          {"request_id": rid2, "slot_id": 1, "lesson_date": "2026-12-15"})
    check(client, "Перенос брони на свободный слот", "POST", f"/api/bookings/{bid}/reschedule", 200, S,
          {"slot_id": 2, "lesson_date": "2026-12-16"})
    check(client, "Освободившийся после переноса слот можно забронировать", "POST", "/api/bookings/", 201, S,
          {"request_id": rid2, "slot_id": 1, "lesson_date": MONDAY})
    check(client, "Перенос на занятый слот", "POST", f"/api/bookings/{bid}/reschedule", 409, S,
          {"slot_id": 1, "lesson_date": MONDAY})
    check(client, "Отмена брони с указанием причины", "POST", f"/api/bookings/{bid}/cancel", 200, T,
          {"reason": "Репетитор заболел"}, has=lambda b: b["status"] == "cancelled")
    check(client, "Повторная отмена брони", "POST", f"/api/bookings/{bid}/cancel", 409, S, {"reason": "x"})


def test_complete(client, S, T):
    _, bid = booking(client, S, T, date="2026-12-21")
    pay(client, S, bid, "evt-book-1")
    check(client, "Ученику запрещено подтверждать проведение", "POST", f"/api/bookings/{bid}/complete", 403, S)
    check(client, "Репетитор подтверждает проведение", "POST", f"/api/bookings/{bid}/complete", 200, T,
          has=lambda b: b["status"] == "done")
    check(client, "Проведённую бронь отменить нельзя", "POST", f"/api/bookings/{bid}/cancel", 409, S, {"reason": "x"})
    check(client, "Действия с чужой бронью", "POST", "/api/bookings/99/cancel", 404, S, {"reason": "x"})
