from typing import Annotated, Literal

from fastapi import Depends, Query
from pydantic import BaseModel


class Paging:
    def __init__(self, page: Annotated[int, Query(ge=1)] = 1, size: Annotated[int, Query(le=100)] = 20):
        self.page = page
        self.size = size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.size


class SortOrder(BaseModel):
    sort: Literal["title", "created"] = "created"
    descending: bool = True

    def sql(self) -> str:
        return f"{self.sort} {'desc' if self.descending else 'asc'}"


Page = Annotated[Paging, Depends()]
