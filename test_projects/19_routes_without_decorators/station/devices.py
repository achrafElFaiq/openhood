from fastapi import APIRouter, Depends, Request

from station.registry import Registry, registry

router = APIRouter(prefix="/devices")


@router.api_route("/{serial}", methods=["GET", "HEAD"])
def show(serial: str, devices: Registry = Depends(registry)):
    return devices.get(serial) or {}


@router.api_route("/{serial}/config", methods=["PUT", "POST"])
async def configure(serial: str, request: Request, devices: Registry = Depends(registry)):
    config = await request.json()
    devices.put(serial, config)
    return await devices.push(serial)
