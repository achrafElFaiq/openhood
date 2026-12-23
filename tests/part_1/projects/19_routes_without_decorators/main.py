import fastapi

from station import alerts, devices, live, readings

app = fastapi.FastAPI(title="Weather station")

api = fastapi.APIRouter(prefix="/api")
api.add_api_route("/readings", readings.latest)
api.add_api_route("/readings", readings.ingest, methods=["POST"], status_code=202)
api.add_api_route("/readings/{sensor}/average", endpoint=readings.average, methods=["GET"])
api.add_api_websocket_route("/live/{sensor}", live.follow)
api.include_router(devices.router)
app.include_router(api)

app.add_api_route("/alerts/{alert_id}", alerts.acknowledge, methods=["PUT", "PATCH"])
app.add_api_route(path="/alerts", endpoint=alerts.list_alerts, methods=["GET"], name="alerts")
app.add_route("/ping", alerts.ping)
