def open_valve(zone: str, seconds: int = 30):
    """Open one valve.

    It closes by itself."""
    return {"zone": zone, "seconds": seconds}
