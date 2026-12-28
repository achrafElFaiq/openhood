from psycopg_pool import ConnectionPool

from depot.settings import DSN

pool = ConnectionPool(DSN, open=False)


def get_cursor():
    pool.open()
    with pool.connection() as conn:
        with conn.cursor() as cur:
            yield cur
