from fastapi import Depends, FastAPI, HTTPException

from admin_api.auth import require_admin
from library.catalog import register, remove
from library.loans import desk

admin = FastAPI(title="City library back office", dependencies=[Depends(require_admin)])


@admin.put("/inventory/{isbn}")
async def add_to_inventory(isbn: str, copies: int = 1):
    return await register(isbn, copies)


@admin.delete("/inventory/{isbn}", status_code=204)
def withdraw(isbn: str):
    if not remove(isbn):
        raise HTTPException(404)


@admin.get("/loans")
def all_loans():
    return desk.loans
