from uuid import UUID

from fastapi import APIRouter

router = APIRouter()


@router.put("/{number}/parcel", summary="Put a parcel in a locker")
def fill(number: int, parcel: UUID):
    """The code is sent to the customer."""
    return {"number": number, "parcel": parcel}


@router.delete("/{number}/parcel")
def empty(number: int, code: str):
    return {"number": number}
