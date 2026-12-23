from fastapi import APIRouter

router = APIRouter(tags=["search"])

RESTAURANTS = ["Chez Lina", "Sushi Bar", "Pizza Nova"]


@router.get("/search")
def search_by_name(q: str):
    return [name for name in RESTAURANTS if q.lower() in name.lower()]
