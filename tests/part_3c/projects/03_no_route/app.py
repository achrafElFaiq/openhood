"""An app without any route, nor title, nor description."""
from fastapi import FastAPI
from openhood import openhood

app = FastAPI()
openhood(app)
