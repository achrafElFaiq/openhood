from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import BackgroundTasks, Body, Depends, Header, Query, Request, Response


async def tenant(x_tenant: Annotated[str, Header()]):
    return x_tenant


async def database(tenant: Annotated[str, Depends(tenant)], replica: bool = False) -> AsyncIterator[dict]:
    yield {"tenant": tenant, "replica": replica}


def user(request: Request, response: Response, tasks: BackgroundTasks, db: Annotated[dict, Depends(database)], token: str = Query(alias="access-token")):
    return token


class Paging:
    def __init__(self, page: int = 1, size: int = Query(50, le=100)):
        self.page, self.size = page, size


@dataclass
class Period:
    start: str
    end: str = "now"


class RoleChecker:
    def __init__(self, role):
        self.role = role

    def __call__(self, user: Annotated[str, Depends(user)], x_role: str | None = Header(None)):
        return self.role


def truck_exists(truck: int):
    return truck


def reason(reason: Annotated[str, Body(embed=True)]):
    return reason


def limit_low(limit: int = 5):
    return limit


def limit_again(limit: int = 5):
    return limit


Db = Annotated[dict, Depends(database)]
