from typing import Annotated

from fastapi import Depends, HTTPException, Security
from fastapi.security import (
    APIKeyCookie,
    APIKeyHeader,
    HTTPAuthorizationCredentials,
    HTTPBasic,
    HTTPBearer,
    OAuth2PasswordBearer,
    SecurityScopes,
)

oauth2 = OAuth2PasswordBearer(tokenUrl="token", scopes={"deeds": "Read deeds", "sign": "Sign"})
api_key = APIKeyHeader(name="X-API-Key", auto_error=False)
cookie = APIKeyCookie(name="notary", auto_error=False)
bearer = HTTPBearer(auto_error=False)
basic = HTTPBasic()


def current_user(scopes: SecurityScopes, token: Annotated[str, Depends(oauth2)], otp: str | None = None):
    if not token:
        raise HTTPException(401)
    return token


Signer = Annotated[str, Security(current_user, scopes=["sign"])]
Machine = Annotated[str | None, Security(api_key)]
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
