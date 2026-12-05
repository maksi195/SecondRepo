from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
import uvicorn
from database.connection import conn
from services.seed import seed
from routes.accounts import account_router
from routes.catalog import catalog_router
from routes.bookings import request_router, booking_router
from routes.payments import payment_router
from routes.messages import message_router, review_router
from routes.admin import admin_router
from routes.notifications import notification_router
from routes.pages import page_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    conn()   # создание таблиц
    seed()   # демонстрационные учётные записи
    yield

app = FastAPI(title="Платформа репетиторства", lifespan=lifespan)

app.include_router(account_router, prefix="/api/auth")
app.include_router(catalog_router, prefix="/api/catalog")
app.include_router(request_router, prefix="/api/requests")
app.include_router(message_router, prefix="/api/requests")
app.include_router(booking_router, prefix="/api/bookings")
app.include_router(payment_router, prefix="/api/payments")
app.include_router(review_router, prefix="/api/reviews")
app.include_router(admin_router, prefix="/api/admin")
app.include_router(notification_router, prefix="/api/notifications")

# ПР10: статические файлы (CSS, JS) и страницы на Jinja2
app.mount("/static", StaticFiles(directory="static"), name="static")
app.include_router(page_router)


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
