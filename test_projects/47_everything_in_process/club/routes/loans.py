from fastapi import APIRouter, Depends, HTTPException

from club import ledger, requests
from club.bus import producer
from club.database import members

router = APIRouter()


async def current_member(member_id: int = 1) -> dict:
    member = await members.fetch_one(member_id)
    if member is None:
        raise HTTPException(401)
    return member


@router.post("", status_code=201)
def create_loan(game_id: int, member: dict = Depends(current_member)):
    loan = requests.post(game_id, member["name"])
    producer.send("loan.created", {"id": loan.id, "member": loan.member})
    return loan


@router.get("/balance")
def my_balance(member: dict = Depends(current_member)):
    return {"cents": ledger.balance(member["name"])}


@router.get("/{loan_id}")
def read_loan(loan_id: int):
    loan = requests.get(loan_id)
    if loan is None:
        raise HTTPException(404)
    return loan
