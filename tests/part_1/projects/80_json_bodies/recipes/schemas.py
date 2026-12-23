from dataclasses import dataclass, field
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field, RootModel
from typing_extensions import TypedDict

T = TypeVar("T")


class Quantity(BaseModel):
    amount: float
    unit: str = "g"


class Ingredient(BaseModel):
    name: str
    quantity: Quantity
    replaces: list["Ingredient"] = []


class Recipe(BaseModel):
    title: str
    ingredients: dict[str, Ingredient]


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int


class Edit[V](BaseModel):
    before: V
    after: V


class Bake(BaseModel):
    kind: Literal["bake"]
    degrees: int


class Boil(BaseModel):
    kind: Literal["boil"]


class Steps(RootModel[list[str]]):
    pass


@dataclass
class Note:
    text: str
    stars: int = 5
    readers: list[str] = field(default_factory=list)


class Shopping(TypedDict):
    shop: str
    items: list[str]
