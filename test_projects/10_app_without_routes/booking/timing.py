import logging
import time

logger = logging.getLogger("booking")


async def log_duration(request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    logger.info("%s %s %.3fs", request.method, request.url.path, time.perf_counter() - started)
    return response
