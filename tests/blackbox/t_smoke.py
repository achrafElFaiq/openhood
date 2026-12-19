from harness import *
import httpx, json
a = App(BB+"/apps/smoke", "smoke", 9100, 9101).start()
try:
    print(httpx.get(a.url("/hello/3?q=z")).json())
    time.sleep(1.5)
    for ep in ["/api/live", "/api/overview", "/api/runs", "/api/facts", "/api/source", "/api/run"]:
        print("=====", ep); print(json.dumps(a.dash(ep))[:3000])
finally:
    a.stop()
