from app.repositories.base import Repository


class MemoryRepository(Repository):
    def __init__(self, rows: list[dict]):
        self.rows = {row["id"]: row for row in rows}

    def list(self):
        return list(self.rows.values())

    def get(self, item_id):
        return self.rows.get(item_id)

    def insert(self, values):
        new_id = max(self.rows, default=0) + 1
        self.rows[new_id] = {**values, "id": new_id}
        return new_id
