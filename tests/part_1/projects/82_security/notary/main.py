from __future__ import annotations

from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, Request, Response, Security
from fastapi.requests import HTTPConnection
from fastapi.security import HTTPBasicCredentials, OAuth2PasswordRequestForm
from openhood import openhood

from notary.auth import Bearer, Machine, Signer, basic, cookie, current_user

app = FastAPI(title="Notary")


@app.post("/token")
def token(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    return {"access_token": form.username, "token_type": "bearer"}


@app.get("/deeds", dependencies=[Security(current_user, scopes=["deeds"])])
def deeds(request: Request, response: Response, year: int | None = None):
    return []


@app.post("/deeds/{deed}/signature")
async def sign(deed: str, who: Signer, background_tasks: BackgroundTasks, connection: HTTPConnection):
    return who


@app.get("/machine")
def machine(key: Machine, session: Annotated[str | None, Depends(cookie)], bearer: Bearer):
    return key


@app.get("/admin")
def admin(credentials: Annotated[HTTPBasicCredentials, Depends(basic)]):
    return credentials.username


openhood(app)
