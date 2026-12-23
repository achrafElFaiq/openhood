from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Press")
partners = FastAPI(title="Press partners")


@partners.get("/feeds/{feed}")
def feed(feed: str, limit: int = 20):
    return []


@app.get("/articles")
def articles():
    return []


app.host("partners.press.example", partners, name="partners")
openhood(app)
