import sqlite3

from app.repositories.base import Repository


class SqliteRepository(Repository):
    def __init__(self, table: str, path: str = "clinic.db"):
        self.table = table
        self.path = path

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def list(self):
        with self.connect() as conn:
            return [dict(row) for row in conn.execute(f"SELECT * FROM {self.table}")]

    def get(self, item_id):
        with self.connect() as conn:
            row = conn.execute(f"SELECT * FROM {self.table} WHERE id = ?", (item_id,)).fetchone()
        return dict(row) if row else None

    def insert(self, values):
        marks = ", ".join("?" for _ in values)
        with self.connect() as conn:
            cursor = conn.execute(
                f"INSERT INTO {self.table} ({', '.join(values)}) VALUES ({marks})", tuple(values.values())
            )
        return cursor.lastrowid
