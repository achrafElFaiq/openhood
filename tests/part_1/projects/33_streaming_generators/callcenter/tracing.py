import logging
import time
from contextlib import asynccontextmanager, contextmanager

log = logging.getLogger(__name__)


def emit(name: str, seconds: float) -> None:
    log.info("%s took %.3fs", name, seconds)


@contextmanager
def span(name: str):
    started = time.perf_counter()
    try:
        yield
    finally:
        emit(name, time.perf_counter() - started)


@asynccontextmanager
async def async_span(name: str):
    with span(name):
        yield


class Timer:
    def __init__(self, name: str):
        self.name = name
        self.seconds = 0.0

    def __enter__(self):
        self.started = time.perf_counter()
        return self

    def __exit__(self, *exc_info):
        self.seconds = time.perf_counter() - self.started
        emit(self.name, self.seconds)

    @property
    def text(self) -> str:
        return f"{self.seconds:.3f}"
