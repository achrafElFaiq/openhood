import os
from typing import Annotated, Any

import psycopg
from fastapi import Depends


def dsn() -> str:
    return os.environ.get("ARCHIVE_DSN", "postgresql://archive@db/archive")


def get_connection(url: Annotated[str, Depends(dsn)]):
    connection = psycopg.connect(url)
    try:
        yield connection
    finally:
        connection.close()


Connection = Annotated[Any, Depends(get_connection)]
