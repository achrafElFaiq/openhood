import functools
import logging
import time
from functools import wraps

from bank import audit

logger = logging.getLogger("bank")
FEATURES: dict[str, str] = {}


def timed(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        started = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            logger.info("%s took %.3fs", func.__name__, time.perf_counter() - started)

    return wrapper


def audited(action: str):
    def decorator(func):
        @functools.wraps(func)
        async def inner(*args, **kwargs):
            result = await func(*args, **kwargs)
            await audit.record(action, result)
            return result

        return inner

    return decorator


def feature(name: str):
    def mark(func):
        FEATURES[name] = func.__name__
        return func

    return mark


class retry:
    def __init__(self, times: int):
        self.times = times

    def __call__(self, func):
        @wraps(func)
        async def attempt(*args, **kwargs):
            for left in range(self.times, 0, -1):
                try:
                    return await func(*args, **kwargs)
                except TimeoutError:
                    if left == 1:
                        raise

        return attempt
