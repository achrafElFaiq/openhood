from typing import Annotated

from fastapi import Depends, Security
from fastapi.security import OAuth2PasswordBearer, SecurityScopes

scheme = OAuth2PasswordBearer("login", auto_error=False)


def me(scopes: SecurityScopes, token: Annotated[str | None, Depends(scheme)], shop: str = "main"):
    return token


Me = Annotated[str, Security(me, scopes=["customer"])]
Admin = Annotated[str, Security(me, scopes=["admin"])]
