from fastapi import Depends, FastAPI

from gym.auth import current_member
from gym.views import bookings, classes, health, members, version

app = FastAPI(title="Gym")

API_ROUTERS = [
    (members.router, "/members", "members"),
    (classes.router, "/classes", "classes"),
]

for router, prefix, tag in API_ROUTERS:
    app.include_router(router, prefix=f"/api{prefix}", tags=[tag])

for module in (health, version):
    app.include_router(module.router)

PRIVATE = {"/bookings": bookings.router}

for path, private_router in PRIVATE.items():
    app.include_router(private_router, prefix="/api" + path, dependencies=[Depends(current_member)])
