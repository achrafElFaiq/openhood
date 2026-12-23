import os

from sqlalchemy import Engine, create_engine, text

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://hotel:hotel@db.test/hotel")


def make_engine() -> Engine:
    return create_engine(DATABASE_URL, pool_pre_ping=True)


def ensure_schema(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("create table if not exists rooms (id serial primary key, name text)"))
