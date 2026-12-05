# К4. Оплата (UC-6)
from tests.conftest import check
from tests.helpers import booking


def test_payment_failed_then_success(client, S, T):
    _, bid = booking(client, S, T)
    gw = check(client, "Создание платежа по брони", "POST", "/api/payments/", 201, S, {"booking_id": bid},
               has=lambda b: b["status"] == "pending" and b["amount"] == 1500)["gateway_id"]
    check(client, "Callback шлюза: отказ", "POST", "/api/payments/callback", 200, None,
          {"event_id": "e-fail", "gateway_id": gw, "result": "failed"},
          has=lambda b: b["payment_status"] == "failed" and b["booking_status"] == "awaiting_payment")
    gw2 = check(client, "Повторная оплата после отказа", "POST", "/api/payments/", 201, S, {"booking_id": bid})["gateway_id"]
    check(client, "Callback шлюза: успешная оплата", "POST", "/api/payments/callback", 200, None,
          {"event_id": "e-ok", "gateway_id": gw2, "result": "success"}, has=lambda b: b["booking_status"] == "paid")
    check(client, "Повторный callback с тем же событием", "POST", "/api/payments/callback", 200, None,
          {"event_id": "e-ok", "gateway_id": gw2, "result": "success"}, has="уже обработано")
    check(client, "Оплата уже оплаченной брони", "POST", "/api/payments/", 409, S, {"booking_id": bid})
    check(client, "Список платежей ученика", "GET", "/api/payments/", 200, S, has=lambda b: len(b) == 2)


def test_payment_errors(client, S, T):
    check(client, "Репетитору запрещено создавать платёж", "POST", "/api/payments/", 403, T, {"booking_id": 1})
    check(client, "Платёж по несуществующей брони", "POST", "/api/payments/", 404, S, {"booking_id": 99})
    check(client, "Callback по неизвестному платежу", "POST", "/api/payments/callback", 404, None,
          {"event_id": "e-x", "gateway_id": "gw-none", "result": "success"})
    check(client, "Callback с недопустимым результатом", "POST", "/api/payments/callback", 422, None,
          {"event_id": "e-y", "gateway_id": "gw-none", "result": "maybe"})
