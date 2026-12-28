import meilisearch
from fastapi import APIRouter

router = APIRouter(tags=["search"])
index = meilisearch.Client("http://meili.test:7700").index("restaurants")


def run_query(text: str, limit: int):
    return index.search(text, {"limit": limit})["hits"]


@router.get("/search")
def search_restaurants(q: str, limit: int = 10):
    return run_query(q, limit)
