import httpx

from payments.correlation import current_correlation_id

client = httpx.AsyncClient(base_url="https://psp.test", timeout=15)


def headers() -> dict:
    return {"Authorization": "Bearer test-key", "X-Correlation-Id": current_correlation_id()}


async def charge(amount: int, currency: str, card_token: str) -> dict:
    response = await client.post(
        "/charges",
        json={"amount": amount, "currency": currency, "source": card_token},
        headers=headers(),
    )
    return response.json()


async def refund(charge_id: str) -> dict:
    response = await client.request("POST", f"/charges/{charge_id}/refund", headers=headers())
    return response.json()
