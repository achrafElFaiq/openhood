from fastapi import APIRouter, Depends
from pydantic import BaseModel

from warehouse.auth import require_supervisor
from warehouse.services.stock import StockService, get_stock

router = APIRouter(tags=["bins"])


class Move(BaseModel):
    sku: str
    quantity: int
    target_bin: str


@router.get("/{bin_id}")
def read_bin(zone_id: str, bin_id: str, stock: StockService = Depends(get_stock)):
    return stock.contents(zone_id, bin_id)


@router.post("/{bin_id}/moves", status_code=201, dependencies=[Depends(require_supervisor)])
def create_move(zone_id: str, bin_id: str, move: Move, stock: StockService = Depends(get_stock)):
    return stock.move(zone_id, bin_id, move.target_bin, move.sku, move.quantity)
