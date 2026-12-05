import os
from sqlmodel import SQLModel, Session, create_engine

# Файл базы данных создаётся автоматически в папке проекта.
# Для автотестов путь подменяется переменной окружения TUTORS_DB.
database_file = os.getenv("TUTORS_DB", "tutors.db")
database_connection_string = f"sqlite:///{database_file}"
connect_args = {"check_same_thread": False}

engine_url = create_engine(database_connection_string, echo=False, connect_args=connect_args)


def conn():
    # импорт моделей нужен, чтобы все таблицы попали в metadata
    import models  # noqa: F401
    SQLModel.metadata.create_all(engine_url)


def get_session():
    with Session(engine_url) as session:
        yield session
