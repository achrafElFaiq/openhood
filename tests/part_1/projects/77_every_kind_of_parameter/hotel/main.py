from fastapi import FastAPI
from openhood import openhood

from hotel import new_style, old_style

app = FastAPI(title="Hotel")
app.include_router(old_style.router)
app.include_router(new_style.router)
openhood(app)
