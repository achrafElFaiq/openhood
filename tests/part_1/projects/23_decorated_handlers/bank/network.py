import httpx

from bank.decorators import retry


@retry(times=3)
async def settle(target: str, amount: int) -> str:
    async with httpx.AsyncClient(base_url="https://settlement.test") as http:
        answer = await http.post("/payments", json={"iban": target, "amount": amount})
    return answer.json()["reference"]
