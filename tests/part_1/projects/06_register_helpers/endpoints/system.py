import time

STARTED = time.time()


def uptime() -> float:
    return round(time.time() - STARTED, 1)


def status():
    return {"uptime": uptime()}


def add_system_routes(application):
    application.add_api_route("/status", status, methods=["GET"])
