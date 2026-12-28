import redis

client = redis.Redis(host="cache.test", decode_responses=True)

ROWS = "ABC"


class SeatMap:
    def __init__(self, screening_id: int):
        self.key = f"screening:{screening_id}:held"

    def all_seats(self) -> set[str]:
        return {f"{row}{number}" for row in ROWS for number in range(1, 11)}

    def free(self) -> list[str]:
        return sorted(self.all_seats() - client.smembers(self.key))

    def hold(self, seat: str) -> bool:
        return seat in self.all_seats() and bool(client.sadd(self.key, seat))
