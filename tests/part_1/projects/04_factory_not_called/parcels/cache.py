import json
import os

import redis


class LabelCache:
    def __init__(self, client, ttl: int = 300):
        self.client = client
        self.ttl = ttl

    @classmethod
    def from_env(cls):
        return cls(redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://cache.test:6379/0")))

    def load(self, number: str):
        raw = self.client.get(f"parcel:{number}")
        return json.loads(raw) if raw else None

    def save(self, number: str, status: dict):
        self.client.setex(f"parcel:{number}", self.ttl, json.dumps(status))

    def forget(self, number: str):
        self.client.delete(f"parcel:{number}")
