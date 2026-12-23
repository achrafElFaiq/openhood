from fastapi import FastAPI
from openhood import openhood

from kitchen.menu import dishes

app = FastAPI()
app.get("/dishes")(dishes)
openhood(app)
