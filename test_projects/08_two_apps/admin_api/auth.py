import os
import secrets

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

api_key = APIKeyHeader(name="X-Admin-Key")


def matches(key: str) -> bool:
    return secrets.compare_digest(key, os.environ.get("ADMIN_KEY", "test-key"))


def require_admin(key: str = Security(api_key)) -> None:
    if not matches(key):
        raise HTTPException(403)
