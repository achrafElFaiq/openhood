from enum import StrEnum
from functools import wraps
from typing import Annotated, Generic, TypeVar

from fastapi import Depends, Header, HTTPException, Query
from pydantic import BaseModel

T = TypeVar("T")


class Tag(StrEnum):
    patients = "patients"
    visits = "visits"
    ops = "operations"


class Page(BaseModel, Generic[T]):
    items: list[T]
    next: str | None = None


class Paging(BaseModel):
    cursor: str | None = None
    limit: int = 25


PagingQuery = Annotated[Paging, Query()]


async def clinic_id(x_clinic: Annotated[int, Header()]):
    return x_clinic


async def staff(clinic: Annotated[int, Depends(clinic_id)], authorization: Annotated[str | None, Header()] = None):
    if authorization is None:
        raise HTTPException(401)
    return authorization


def logged(function):
    @wraps(function)
    async def wrapper(*args, **kwargs):
        return await function(*args, **kwargs)

    return wrapper


def crud(router, model, name):
    """The two routes every resource has."""

    @router.get("", response_model=Page[model], summary=f"List {name}")
    async def list_all(paging: PagingQuery):
        return Page(items=[])

    @router.get("/{item_id}", response_model=model, summary=f"One {name[:-1]}")
    async def get_one(item_id: int):
        raise HTTPException(404)
