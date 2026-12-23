_BUCKETS: dict[str, dict[str, str]] = {}


class MemoryStore:
    def __init__(self, bucket: str):
        self._objects = _BUCKETS.setdefault(bucket, {})

    def save(self, key: str, text: str) -> None:
        self._objects[key] = text

    def load(self, key: str) -> str | None:
        return self._objects.get(key)
