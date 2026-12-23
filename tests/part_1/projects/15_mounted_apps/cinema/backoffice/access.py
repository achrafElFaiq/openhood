from fastapi import HTTPException, Request


def require_staff(request: Request) -> str:
    user = request.headers.get("x-staff-user")
    if not user:
        raise HTTPException(status_code=401)
    return user
