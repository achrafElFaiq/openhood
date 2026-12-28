from fastapi import Depends, Header, HTTPException

OPERATORS = {
    "B-100": {"name": "Ines", "role": "operator"},
    "B-200": {"name": "Tom", "role": "supervisor"},
}


def find_operator(badge: str):
    return OPERATORS.get(badge)


def read_badge(x_badge: str = Header()) -> str:
    return x_badge.strip().upper()


def require_operator(badge: str = Depends(read_badge)) -> dict:
    operator = find_operator(badge)
    if operator is None:
        raise HTTPException(status_code=401, detail="Unknown badge")
    return operator


def require_supervisor(operator: dict = Depends(require_operator)) -> dict:
    if operator["role"] != "supervisor":
        raise HTTPException(status_code=403, detail="Supervisor only")
    return operator
