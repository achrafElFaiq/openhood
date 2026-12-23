from fastapi import FastAPI
from openhood import openhood

public = FastAPI(title="Radio", version="3")
openhood(public)


@public.get("/now")
def now_playing():
    return {"title": "Blue in Green"}


@public.get("/status")
def status():
    return "on air"
