from fastapi import APIRouter, Depends, HTTPException

from gym import reservations
from gym.auth import current_member

router = APIRouter()


@router.post("/{class_id}")
def book_class(class_id: int, member: str = Depends(current_member)):
    try:
        return reservations.book(member, class_id)
    except LookupError:
        raise HTTPException(status_code=404, detail="Class not found")
