from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Kiosk")
openhood(app, root="no/such/folder")
