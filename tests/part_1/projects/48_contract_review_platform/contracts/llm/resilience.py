from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential


def is_transient(error: BaseException) -> bool:
    return isinstance(error, TimeoutError) or getattr(error, "status_code", 0) in (429, 500, 503)


resilient = retry(
    retry=retry_if_exception(is_transient),
    stop=stop_after_attempt(3),
    wait=wait_exponential(max=8),
    reraise=True,
)
