from fastapi import APIRouter
from sqlalchemy import text

from contracts.dependencies import ContainerDep, SessionDep

router = APIRouter()


@router.get("/health/live")
def live():
    return {"status": "up"}


@router.get("/health/ready")
async def ready(container: ContainerDep, session: SessionDep):
    await container.redis.ping()
    await session.execute(text("SELECT 1"))
    return {"status": "ready"}
