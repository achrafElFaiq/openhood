from fastapi import FastAPI
from openhood import openhood

app = FastAPI()


@app.get("/")
def root():
    return {}


openhood(app)
