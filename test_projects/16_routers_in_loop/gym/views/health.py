from fastapi import APIRouter

from gym.database import client

router = APIRouter(tags=["ops"])


@router.get("/healthz")
def healthz():
    client.admin.command("ping")
    return {"ok": True}
