from gateway.registry import endpoint


@endpoint("/carriers", tags=["carriers", "public"])
def carriers(country: str | None = None):
    return []


@endpoint("/carriers/{code}/rates", "POST", tags=["carriers"])
def rates(code: str, weights: list[float], currency: str = "EUR"):
    return []


@endpoint("/carriers/{code}/health", "GET", "HEAD", include_in_schema=False)
def health(code: str):
    return True
