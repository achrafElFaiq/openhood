import sqlite3

connection = sqlite3.connect(":memory:", check_same_thread=False)


class MemberDatabase:
    def __init__(self) -> None:
        self.rows: dict[int, dict] = {}
        self.connected = False

    async def connect(self) -> None:
        self.connected = True
        await self.execute("insert", {"id": 1, "name": "Ana"})

    async def disconnect(self) -> None:
        self.connected = False

    async def execute(self, statement: str, values: dict) -> None:
        if statement == "insert":
            self.rows[values["id"]] = values

    async def fetch_one(self, member_id: int) -> dict | None:
        return self.rows.get(member_id)


members = MemberDatabase()


def create_tables() -> None:
    cursor = connection.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS games (id INTEGER PRIMARY KEY, title TEXT, players INTEGER)")
    cursor.execute("INSERT OR IGNORE INTO games VALUES (1, 'Harbour', 4), (2, 'Lantern', 2)")
    connection.commit()


def query(statement: str, *values) -> list[tuple]:
    return connection.execute(statement, values).fetchall()
