import os
import secrets

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

api_key_header = APIKeyHeader(name="X-API-Key")


async def require_api_key(key: str = Security(api_key_header)) -> str:
    if not secrets.compare_digest(key, os.getenv("BILLING_API_KEY", "test-key")):
        raise HTTPException(status_code=403, detail="Invalid API key")
    return key
