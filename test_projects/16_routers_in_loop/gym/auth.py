import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

bearer = OAuth2PasswordBearer(tokenUrl="token")


def decode(token: str) -> dict:
    return jwt.decode(token, "test-secret", algorithms=["HS256"])


def current_member(token: str = Depends(bearer)) -> str:
    claims = decode(token)
    if "sub" not in claims:
        raise HTTPException(status_code=401)
    return claims["sub"]
