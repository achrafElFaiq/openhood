from decimal import Decimal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class Camel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Product(Camel):
    product_id: UUID = Field(default_factory=uuid4)
    unit_price: Decimal
    in_stock: bool = True


class Line(Camel):
    product_id: UUID
    how_many: int = 1


class Filters(Camel):
    max_price: Decimal | None = None
    only_new: bool = False


class Address(Camel):
    street: str
    zip_code: str = ""
