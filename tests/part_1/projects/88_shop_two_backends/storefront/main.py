from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, FastAPI, Form, Header, Query, Response
from openhood import openhood

from common.auth import Me
from common.models import Address, Filters, Line, Product

app = FastAPI(title="Storefront", version="2026.12", docs_url="/")
catalogue = APIRouter(prefix="/products", tags=["catalogue"])
cart = APIRouter(prefix="/cart", tags=["cart"])


@catalogue.get("")
def products(filters: Annotated[Filters, Query()], accept_language: Annotated[str, Header()] = "en") -> list[Product]:
    return []


@catalogue.get("/{product_id}")
def product(product_id: UUID) -> Product:
    return Product(product_id=product_id, unit_price=1)


@catalogue.get("/{product_id}/similar", deprecated=True)
def similar(product_id: UUID, top: Annotated[int, Query(alias="$top")] = 3) -> list[Product]:
    return []


@catalogue.head("/{product_id}")
def product_exists(product_id: UUID):
    return Response()


@cart.get("")
def read_cart(me: Me):
    """The cart of the customer."""
    return []


@cart.put("/lines")
def set_lines(lines: list[Line], me: Me):
    return lines


@cart.post("/lines")
def add_line(line: Line, me: Me, gift: bool = False):
    return line


@cart.delete("/lines/{product_id}")
def drop_line(product_id: UUID, me: Me):
    return None


@cart.post("/address")
def set_address(address: Annotated[Address, Form()], me: Me):
    return address


app.include_router(catalogue)
app.include_router(cart)


@app.api_route("/pay/{provider}/callback", methods=["GET", "POST"], tags=["payment"])
def paid(provider: str, signature: str = Header(alias="X-Pay-Signature")):
    return provider


openhood(app)
