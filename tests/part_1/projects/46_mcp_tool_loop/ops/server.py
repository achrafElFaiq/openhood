from fastapi import FastAPI

from ops.api import chat, tools

api = FastAPI(title="Operations assistant")
api.include_router(chat.router)
api.include_router(tools.router, prefix="/tools")
