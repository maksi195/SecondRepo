# Общие настройки автотестов: изолированная база SQLite и протокол «ожидалось / получено»
import os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ["TUTORS_DB"] = os.path.join(tempfile.gettempdir(), "tutors_test.db")  # рабочая tutors.db не меняется

import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel
from database.connection import engine_url, conn
from services.seed import seed
from main import app

RESULTS = []          # строки протокола
USED = set()          # задействованные операции API
OPERATIONS = []       # все операции API из схемы OpenAPI
for path, methods in app.openapi()["paths"].items():
    for m in methods:
        rx = "^" + re.sub(r"\{[^/]+\}", r"[^/]+", path) + "$"
        OPERATIONS.append((m.upper(), path, re.compile(rx)))

STATUS_TEXT = {200: "успешно", 201: "создано", 400: "ошибка запроса", 401: "требуется вход",
               403: "доступ запрещён", 404: "не найдено", 409: "конфликт", 422: "ошибка проверки"}


def reset_db():
    SQLModel.metadata.drop_all(engine_url)
    conn()
    seed()


@pytest.fixture(scope="module")
def client():
    reset_db()
    with TestClient(app) as c:
        yield c


def login(c, email, password):
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    c.cookies.clear()
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="module")
def S(client): return login(client, "student@tutors.ru", "student123")


@pytest.fixture(scope="module")
def T(client): return login(client, "tutor@tutors.ru", "tutor123")


@pytest.fixture(scope="module")
def A(client): return login(client, "admin@tutors.ru", "admin123")


def check(c, name, method, url, expected, headers=None, json=None, has=None):
    """Выполняет запрос, сравнивает код ответа (и признак результата) с ожидаемым, пишет строку протокола."""
    r = c.request(method, url, headers=headers or {}, json=json)
    c.cookies.clear()
    path = url.split("?")[0]
    for m, p, rx in OPERATIONS:
        if m == method and rx.match(path):
            USED.add((m, p))
    try:
        body = r.json()
    except Exception:
        body = r.text
    got = f"HTTP {r.status_code}"
    if isinstance(body, dict):
        short = {k: v for k, v in body.items() if k in ("message", "detail", "status", "id", "role", "payment_status", "booking_status")}
        if short:
            got += "; " + ", ".join(f"{k}={v}" for k, v in short.items())[:110]
    elif isinstance(body, list):
        got += f"; список ({len(body)} эл.)"
    else:
        got += "; HTML-страница получена"
    ok = r.status_code == expected
    if has is not None:
        ok = ok and (has(body) if callable(has) else str(has) in (r.text))
    RESULTS.append({"kind": "Положительный" if expected < 400 else "Отрицательный", "name": name, "method": method,
                    "url": url, "expected": f"HTTP {expected}; {STATUS_TEXT.get(expected, '')}", "got": got, "ok": ok})
    assert ok, f"{name}: ожидалось {expected}, получено {r.status_code} {r.text[:200]}"
    return body


def pytest_sessionfinish(session, exitstatus):
    from tests.report import write_report
    write_report(RESULTS, USED, OPERATIONS, session)
