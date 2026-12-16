from contextlib import asynccontextmanager

from fastapi import FastAPI

from handbook.index import HandbookIndex, connect
from handbook.routes import documents, questions


@asynccontextmanager
async def lifespan(app: FastAPI):
    client = connect()
    index = HandbookIndex(client, "handbook")
    await index.ensure_collection()
    app.state.index = index
    yield


app = FastAPI(title="Employee handbook", lifespan=lifespan)
app.include_router(documents.router)
app.include_router(questions.router)
