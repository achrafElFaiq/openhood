from fastapi import APIRouter

from .endpoints import messages_router, models_router, threads_router

api_router = APIRouter(prefix="/v1")
api_router.include_router(threads_router, prefix="/threads", tags=["threads"])
api_router.include_router(messages_router, prefix="/threads/{thread_id}/messages", tags=["messages"])
api_router.include_router(models_router, tags=["models"])
