import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from depot.repositories.parcels import ParcelRepository

router = APIRouter()


def parcels(request: Request) -> ParcelRepository:
    return ParcelRepository(request.app.state.pool)


@router.get("/export")
async def export_parcels(depot: str, repo: ParcelRepository = Depends(parcels)):
    async def lines():
        async for parcel in repo.export(depot):
            yield json.dumps(parcel) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")


@router.get("/{reference}")
async def get_parcel(reference: str, repo: ParcelRepository = Depends(parcels)):
    parcel = await repo.get(reference)
    if parcel is None:
        raise HTTPException(404)
    return parcel


@router.put("/{reference}/depot/{depot}", status_code=204)
async def move_parcel(reference: str, depot: str, repo: ParcelRepository = Depends(parcels)):
    await repo.move(reference, depot)
