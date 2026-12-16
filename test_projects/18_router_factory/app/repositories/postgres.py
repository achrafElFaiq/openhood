import os

import psycopg
from psycopg.rows import dict_row

from app.repositories.base import Repository

DSN = os.getenv("CLINIC_DSN", "postgresql://clinic@db.test/clinic")


class PostgresRepository(Repository):
    def __init__(self, table: str):
        self.table = table

    def list(self):
        with psycopg.connect(DSN, row_factory=dict_row) as conn:
            return conn.execute(f"SELECT * FROM {self.table} ORDER BY id").fetchall()

    def get(self, item_id):
        with psycopg.connect(DSN, row_factory=dict_row) as conn:
            return conn.execute(f"SELECT * FROM {self.table} WHERE id = %s", (item_id,)).fetchone()

    def insert(self, values):
        marks = ", ".join(["%s"] * len(values))
        with psycopg.connect(DSN) as conn:
            row = conn.execute(
                f"INSERT INTO {self.table} ({', '.join(values)}) VALUES ({marks}) RETURNING id",
                tuple(values.values()),
            ).fetchone()
        return row[0]
