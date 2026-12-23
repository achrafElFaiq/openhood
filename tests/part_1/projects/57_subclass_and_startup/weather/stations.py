from fastapi import APIRouter

router = APIRouter()
closed = False


def load():
    return ["brest", "nice"]


def reader(name):
    def read_station(unit: str = "C"):
        return {"station": name, "unit": unit}

    return read_station


@router.post("/calibrate")
def calibrate(offset: float = -0.5):
    return offset
