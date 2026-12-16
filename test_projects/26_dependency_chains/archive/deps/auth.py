import os
from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException, Security
from fastapi.security import OAuth2PasswordBearer, SecurityScopes

from .database import Connection

bearer = OAuth2PasswordBearer(tokenUrl="token", scopes={"read": "Read", "write": "Write"})


@dataclass
class User:
    name: str
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def decode(token: str) -> dict:
    return jwt.decode(token, os.environ.get("JWT_SECRET", "test-key"), algorithms=["HS256"])


def load_user(connection, name: str) -> User | None:
    row = connection.execute("select name, role from users where name = %s", (name,)).fetchone()
    return User(*row) if row else None


def current_user(scopes: SecurityScopes, connection: Connection, token: Annotated[str, Depends(bearer)]) -> User:
    claims = decode(token)
    if not set(scopes.scopes) <= set(claims.get("scopes", [])):
        raise HTTPException(403, "missing scope")
    user = load_user(connection, claims["sub"])
    if user is None:
        raise HTTPException(401, "unknown user")
    return user


CurrentUser = Annotated[User, Security(current_user, scopes=["read"])]


def admin_user(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(403, "admins only")
    return user


AdminUser = Annotated[User, Depends(admin_user)]


def require_scope(scope: str):
    def check(user: Annotated[User, Security(current_user, scopes=[scope])]) -> User:
        return user

    return check


async def verify_api_key(x_api_key: Annotated[str, Header()]):
    if x_api_key != os.environ.get("ARCHIVE_KEY", "test-key"):
        raise HTTPException(401, "bad key")
