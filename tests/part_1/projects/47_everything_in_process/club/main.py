from contextlib import asynccontextmanager

from fastapi import FastAPI

from club import database, listeners  # noqa: F401
from club.routes import games, loans, support


@asynccontextmanager
async def lifespan(app: FastAPI):
    await database.members.connect()
    database.create_tables()
    yield
    await database.members.disconnect()


app = FastAPI(title="Board game club", lifespan=lifespan)
app.include_router(games.router, prefix="/games")
app.include_router(loans.router, prefix="/loans")
app.include_router(support.router, prefix="/support")
