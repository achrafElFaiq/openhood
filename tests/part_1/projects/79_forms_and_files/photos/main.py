from fastapi import FastAPI
from openhood import openhood

from photos.uploads import router

app = FastAPI(title="Photos")
app.include_router(router)
openhood(app)
