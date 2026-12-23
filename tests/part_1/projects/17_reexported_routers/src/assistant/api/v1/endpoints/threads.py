from fastapi import APIRouter

from src.assistant.threads import ThreadStore

router = APIRouter()


@router.post("", status_code=201)
async def open_thread():
    return {"thread_id": ThreadStore.create()}


@router.delete("/{thread_id}", status_code=204)
async def close_thread(thread_id: str):
    ThreadStore.delete(thread_id)
