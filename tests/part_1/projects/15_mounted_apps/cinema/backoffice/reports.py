from fastapi import FastAPI

from cinema.catalogue import now_showing

api = FastAPI(title="Reports")


def revenue(movies: list[dict]) -> float:
    return sum(movie.get("tickets", 0) * 9.5 for movie in movies)


@api.get("/revenue")
def revenue_report(city: str):
    return {"city": city, "revenue": revenue(now_showing(city))}
