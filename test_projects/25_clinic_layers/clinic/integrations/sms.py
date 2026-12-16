import httpx


class SmsGateway:
    def __init__(self, base_url: str, sender: str = "CLINIC"):
        self.base_url = base_url
        self.sender = sender

    async def confirm(self, phone: str, when: str) -> None:
        await self._send(phone, f"Your appointment is booked for {when}")

    async def welcome(self, phone: str) -> None:
        await self._send(phone, "Welcome to the clinic")

    async def _send(self, phone: str, text: str) -> None:
        async with httpx.AsyncClient(base_url=self.base_url) as client:
            response = await client.post("/messages", json={"from": self.sender, "to": phone, "text": text})
            response.raise_for_status()
