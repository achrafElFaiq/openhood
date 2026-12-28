from fastapi import FastAPI

from parking.gates import GateClient
from parking.occupancy import Occupancy
from parking.routes import tickets


class ParkingAPI(FastAPI):
    def __init__(self, *, places: int, gates_url: str, **options):
        super().__init__(**options)
        self.occupancy = Occupancy(places)
        self.gates = GateClient(gates_url)

    def register_routes(self) -> None:
        self.include_router(tickets.router, prefix="/tickets")
        self.add_api_route("/places", self.free_places, methods=["GET"])

        @self.post("/gates/{gate}/open")
        async def open_gate(gate: str):
            return {"opened": await self.gates.open(gate)}

    def free_places(self):
        return {"free": self.occupancy.free()}
