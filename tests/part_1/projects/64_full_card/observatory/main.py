from enum import Enum

from fastapi import FastAPI
from openhood import openhood

from observatory import __version__, about


class Area(Enum):
    stars = "stars"
    domes = "domes"


app = FastAPI(
    title="Observatoire « Étoiles » 東 🔭",
    summary="Ciel & télescopes",
    description=about.DESCRIPTION,
    version=__version__,
    openapi_tags=about.TAGS,
    contact={"name": "Night desk", "email": "night@observatory.example"},
    license_info={"name": "MIT"},
    terms_of_service="https://observatory.example/terms",
)


@app.get("/nights/étoilées", tags=["nights"], summary="Nuits étoilées ✨")
def starry_nights():
    return []


@app.get("/domes/{dome}", tags=[Area.domes])
def dome(dome: str):
    """État d'un dôme.

    <img src=x onerror="document.title='changed'">
    """
    return dome


@app.get("/stars", tags=[Area.stars, "nights"])
def stars(limit: int = 10, name: str = "Véga"):
    """Les étoiles visibles.
    \f
    Internal note: read from the cache.
    """
    return []


@app.get("/logbook", tags=["logbook"])
def logbook():
    return []


@app.get("/")
def home():
    return "✨"


openhood(app)
