from fastapi import FastAPI, HTTPException

from cinema import catalogue
from cinema.public.seats import router as seats_router

app = FastAPI(title="Cinema public API")
app.include_router(seats_router, prefix="/screenings")


@app.get("/movies")
def movies(city: str = "Nantes"):
    return catalogue.now_showing(city)


@app.get("/movies/{movie_id}")
def movie(movie_id: int):
    found = catalogue.find_movie(movie_id)
    if not found:
        raise HTTPException(404, "No such movie")
    return found
