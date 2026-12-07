# Платформа для предоставления услуг репетиторства (СТ, Жарков М.А., ИВТ-ПО-401Б)

FastAPI + SQLModel + SQLite. Модули сгруппированы по функциональным контекстам К1–К6 из ЛР1.

## Запуск (Git Bash, Windows)

```
cd /c/FastAPI_Project/tutors
python -m venv venv
source venv/Scripts/activate
pip install -r requirements.txt
python main.py
```

Swagger: http://127.0.0.1:8000/docs. При первом запуске создаётся файл tutors.db и демонстрационные учётные записи:

| Роль | Email | Пароль |
|---|---|---|
| Администратор | admin@tutors.ru | admin123 |
| Ученик | student@tutors.ru | student123 |
| Репетитор | tutor@tutors.ru | tutor123 |

Учебная версия: письма и уведомления не отправляются, а сохраняются в таблицу notifications;
платёжный шлюз демонстрационный, денежные переводы не выполняются.

## Запуск в Docker (ПР12)

```
cd /c/FastAPI_Project/tutors
cp .env.prod.example .env.prod      # задать свои значения; .env.prod в git не попадает
docker build -t tutors-api:latest .
docker compose up -d
docker ps
```

Приложение (API, Swagger и страницы) доступно на http://localhost:8000. Файл базы SQLite хранится в именованном томе
`tutors_data` (каталог /data в контейнере), поэтому данные сохраняются после `docker compose down` и повторного `up`.
Остановка: `docker compose down` (том удаляется только с ключом `-v`).
