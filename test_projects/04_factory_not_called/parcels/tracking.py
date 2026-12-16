import fastapi

from parcels import carriers

router = fastapi.APIRouter(prefix="/parcels")


def parcel_cache(request: fastapi.Request):
    return request.app.state.cache


def current_status(cache, number: str) -> dict:
    status = cache.load(number)
    if status is None:
        status = carriers.fetch_status(number)
        cache.save(number, status)
    return status


@router.get("/{number}")
def track(number: str, cache=fastapi.Depends(parcel_cache)):
    try:
        return current_status(cache, number)
    except carriers.UnknownCarrier:
        raise fastapi.HTTPException(status_code=422, detail="Unknown carrier")


@router.post("/{number}/refresh")
def refresh(number: str, cache=fastapi.Depends(parcel_cache)):
    cache.forget(number)
    return current_status(cache, number)
