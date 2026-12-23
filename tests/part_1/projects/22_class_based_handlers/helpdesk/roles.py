from fastapi import Header, HTTPException


class RequireRole:
    def __init__(self, role: str):
        self.role = role

    def __call__(self, x_role: str = Header(default="guest")) -> str:
        if x_role != self.role:
            raise HTTPException(status_code=403)
        return x_role
