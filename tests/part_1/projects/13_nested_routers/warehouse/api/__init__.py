from fastapi import APIRouter, Depends

from warehouse.auth import require_operator

from . import carriers, sites

api = APIRouter()
api.include_router(sites.router, prefix="/sites", dependencies=[Depends(require_operator)])
api.include_router(carriers.router)
