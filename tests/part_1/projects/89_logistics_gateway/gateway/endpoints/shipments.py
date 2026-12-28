from typing import Annotated, Literal, TypedDict

from fastapi import Body, Depends, Header, Path, Query

from gateway.registry import endpoint

Reference = Annotated[str, Path(pattern=r"^[A-Z]{3}\d+$", description="Three letters, then digits")]


class Size(TypedDict, total=False):
    length: float
    width: float


async def idempotency(idempotency_key: str | None = Header(default=None)):
    return idempotency_key


@endpoint("/shipments", "POST", status_code=201, dependencies=[Depends(idempotency)])
async def create_shipment(sender: Annotated[str, Body()], receiver: Annotated[str, Body()], size: Size | None = None):
    """Create a shipment."""
    return sender


@endpoint("/shipments/{ref}", "GET", "DELETE")
async def shipment(ref: Reference, expand: Annotated[list[Literal["events", "price"]], Query()] = []):
    return ref


@endpoint("/shipments/{ref}/label.{format}")
async def label(ref: Reference, format: Literal["pdf", "zpl"], dpi: int = 203):
    return ref


@endpoint("/shipments/{ref}/events", "GET", summary="Where it has been", description="Newest first.")
async def events(ref: Reference):
    """Not shown: a description is given."""
    return []
