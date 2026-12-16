from collections.abc import Iterable, Iterator

from .database import Cursor

COLUMNS = ("id", "agent", "seconds")


def read_calls(day: str) -> Iterator[tuple]:
    with Cursor() as cursor:
        cursor.execute("select id, agent, seconds from calls where day = %s", (day,))
        while batch := cursor.fetchmany(500):
            yield from batch


def header() -> Iterator[str]:
    yield ",".join(COLUMNS) + "\n"


def csv_lines(rows: Iterable[tuple]) -> Iterator[str]:
    yield from header()
    for row in rows:
        yield to_line(row)


def to_line(row: tuple) -> str:
    return ",".join(str(value) for value in row) + "\n"
