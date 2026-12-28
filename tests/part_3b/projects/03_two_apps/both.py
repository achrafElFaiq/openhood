"""Runs the two apps in one process, until SIGTERM."""
import os
import signal
import threading

import uvicorn
from app import admin, shop

servers = [uvicorn.Server(uvicorn.Config(app, port=int(os.environ[port]), log_level="warning"))
           for app, port in ((shop, "APP_PORT"), (admin, "ADMIN_PORT"))]
threads = [threading.Thread(target=server.run) for server in servers]
signal.signal(signal.SIGTERM, lambda *_: [setattr(server, "should_exit", True) for server in servers])
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
