# Подготовка состояния: заявка → принятие → бронь → оплата → проведение
from tests.conftest import check

MONDAY = "2026-12-14"   # слот №1 демо-репетитора — понедельник 18:00


def new_request(c, S, comment="Подготовка к ЕГЭ"):
    return check(c, "Ученик отправляет заявку", "POST", "/api/requests/", 201, S,
                 {"service_id": 1, "desired_at": MONDAY + "T18:00:00", "comment": comment})["id"]


def accepted_request(c, S, T):
    rid = new_request(c, S)
    check(c, "Репетитор принимает заявку", "POST", f"/api/requests/{rid}/accept", 200, T)
    return rid


def booking(c, S, T, date=MONDAY, slot=1):
    rid = accepted_request(c, S, T)
    bid = check(c, "Ученик бронирует свободный слот", "POST", "/api/bookings/", 201, S,
                {"request_id": rid, "slot_id": slot, "lesson_date": date})["id"]
    return rid, bid


def pay(c, S, bid, event):
    gw = check(c, "Создание платежа по брони", "POST", "/api/payments/", 201, S, {"booking_id": bid})["gateway_id"]
    check(c, "Callback шлюза: успешная оплата", "POST", "/api/payments/callback", 200, None,
          {"event_id": event, "gateway_id": gw, "result": "success"}, has=lambda b: b["booking_status"] == "paid")
    return gw
