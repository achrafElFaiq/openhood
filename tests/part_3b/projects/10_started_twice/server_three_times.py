"""uvicorn.Server run three times in one script, in a thread as a notebook does. Requests 0 to 29."""
import os
import threading
import time

import httpx
import uvicorn
from app import app

for start in range(3):
    server = uvicorn.Server(uvicorn.Config(app, port=int(os.environ["APP_PORT"]), log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    for n in range(10):
        assert httpx.get(f"http://127.0.0.1:{os.environ['APP_PORT']}/add/{start * 10 + n}", trust_env=False).json() == start * 10 + n + 1
    server.should_exit = True
    thread.join()
