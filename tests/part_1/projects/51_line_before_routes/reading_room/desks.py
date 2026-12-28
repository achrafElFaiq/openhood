from fastapi import APIRouter

router = APIRouter()


@router.get("")
def list_desks():
    return ["north", "south"]


@router.post("/{desk}/lamp")
def switch_lamp(desk: str, on: bool):
    return {"desk": desk, "lamp": on}
