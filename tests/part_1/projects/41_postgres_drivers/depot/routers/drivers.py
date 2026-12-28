from typing import Literal

from fastapi import APIRouter, Depends

from depot.repositories import drivers
from depot.sync_db import get_cursor

router = APIRouter()


@router.get("")
def index(order: Literal["id", "name"] = "id", cur=Depends(get_cursor)):
    return drivers.list_drivers(cur, order)


@router.post("", status_code=201)
def create(name: str, cur=Depends(get_cursor)):
    return {"id": drivers.add_driver(cur, name)}
