from fastapi import Depends, FastAPI

from .deps import RateLimiter, trace_id
from .routers import admin, documents

app = FastAPI(title="Document archive", dependencies=[Depends(trace_id)])

app.include_router(documents.router, prefix="/documents")
app.include_router(admin.router, prefix="/admin", dependencies=[Depends(RateLimiter(per_minute=10))])


@app.get("/ping")
async def ping():
    return "pong"
