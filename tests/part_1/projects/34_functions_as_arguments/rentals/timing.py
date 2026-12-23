import functools
import logging
import time


def timed(function):
    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        started = time.perf_counter()
        try:
            return function(*args, **kwargs)
        finally:
            logging.getLogger("rentals").debug("%s: %.4f", function.__name__, time.perf_counter() - started)

    return wrapper
