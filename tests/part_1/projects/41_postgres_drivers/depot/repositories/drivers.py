from psycopg import sql


def build_query(order: str) -> sql.Composed:
    return sql.SQL("SELECT id, name FROM drivers ORDER BY {}").format(sql.Identifier(order))


def rows(cur) -> list[dict]:
    names = [column.name for column in cur.description]
    return [dict(zip(names, record)) for record in cur.fetchall()]


def list_drivers(cur, order: str) -> list[dict]:
    cur.execute(build_query(order))
    return rows(cur)


def add_driver(cur, name: str) -> int:
    cur.execute("INSERT INTO drivers (name) VALUES (%s) RETURNING id", (name,))
    return cur.fetchone()[0]
