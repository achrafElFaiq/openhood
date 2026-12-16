import psycopg
from psycopg.rows import dict_row

from depot.settings import DSN


def daily_totals(day: str) -> list[dict]:
    with psycopg.connect(DSN, row_factory=dict_row) as conn:
        return conn.execute("SELECT depot, count(*) AS parcels FROM moves WHERE day = %s GROUP BY depot", (day,)).fetchall()


async def refresh_totals() -> None:
    conn = await psycopg.AsyncConnection.connect(DSN, autocommit=True)
    async with conn:
        async with conn.cursor() as cur:
            await cur.execute("REFRESH MATERIALIZED VIEW depot_totals")
