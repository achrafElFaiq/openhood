from fastapi import APIRouter

from gym.members import register, search

router = APIRouter()


@router.get("/")
def search_members(name: str = ""):
    return search(name)


@router.post("/", status_code=201)
def register_member(name: str, plan: str):
    return register(name, plan)
