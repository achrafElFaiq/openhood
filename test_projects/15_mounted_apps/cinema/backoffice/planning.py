class Planning:
    def __init__(self):
        self.screenings: list[dict] = []

    def add(self, movie_id: int, room: str) -> dict:
        screening = {"id": len(self.screenings) + 1, "movie_id": movie_id, "room": room}
        self.screenings.append(screening)
        return screening

    def delete(self, screening_id: int) -> None:
        self.screenings = [s for s in self.screenings if s["id"] != screening_id]
