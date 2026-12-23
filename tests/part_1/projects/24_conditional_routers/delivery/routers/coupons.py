import httpx
from fastapi import APIRouter

router = APIRouter(prefix="/coupons", tags=["coupons"])


@router.get("/{code}")
async def check_coupon(code: str):
    async with httpx.AsyncClient() as client:
        response = await client.get(f"https://coupons.test/{code}")
    return {"valid": response.status_code == 200}
