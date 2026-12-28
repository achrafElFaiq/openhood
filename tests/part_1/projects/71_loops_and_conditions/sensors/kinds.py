def make_reader(kind):
    async def read(sensor: str, last: int = 1):
        return {kind: sensor, "last": last}

    read.__name__ = f"read_{kind}"
    read.__doc__ = f"Last values of a {kind} sensor."
    return read


def set_threshold(kind: str, level: int):
    """Shared by every kind."""
    return level
