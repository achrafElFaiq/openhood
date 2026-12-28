"""A project in several folders: `file` starts from its root."""
from fastapi import FastAPI
from openhood import openhood
from shop.routes import router, second_app
from truth import options

app = FastAPI()
openhood(app, **options(__file__))
app.include_router(router)
app.mount("/mounted", second_app)
