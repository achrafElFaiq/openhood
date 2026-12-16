from fastapi import APIRouter

router = APIRouter(prefix="/version", tags=["ops"])


@router.get("")
async def version():
    return {"version": "1.8.2"}
