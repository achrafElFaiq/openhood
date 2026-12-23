from fastapi import APIRouter

from src.assistant.llm.client import list_models

router = APIRouter(prefix="/models")


@router.get("")
async def available_models():
    return await list_models()
