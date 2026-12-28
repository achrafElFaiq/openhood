from parking.application import ParkingAPI

app = ParkingAPI(title="Car park", places=120, gates_url="http://gates.test")
app.register_routes()
