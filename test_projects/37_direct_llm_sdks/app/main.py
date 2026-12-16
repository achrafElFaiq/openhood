from fastapi import FastAPI

from app.api import replies, threads

app = FastAPI(title="Support desk assistant")
app.include_router(replies.router, prefix="/replies", tags=["replies"])
app.include_router(threads.router, prefix="/threads", tags=["threads"])
