from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.repositories.base import Repository


def crud_router(name: str, schema: type[BaseModel], repository: Repository, writable: bool = True) -> APIRouter:
    router = APIRouter(prefix=f"/{name}", tags=[name])

    @router.get("/", response_model=list[schema])
    def list_items():
        return repository.list()

    @router.get("/{item_id}", response_model=schema)
    def get_item(item_id: int):
        return _or_404(repository.get(item_id), name)

    if writable:

        @router.post("/", response_model=schema, status_code=201)
        def create_item(item: schema):
            return repository.create(item.model_dump())

    return router


def _or_404(row, name: str):
    if row is None:
        raise HTTPException(status_code=404, detail=f"{name}: not found")
    return row
