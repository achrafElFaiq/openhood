from harness import *
import httpx, json
a = App(BB+"/apps/smoke", "smoke", 9100, 9101).start()
try:
    for i in range(3): print(httpx.get(a.url(f"/hello/{i}?q=z")).json())
    for t in range(6):
        time.sleep(1); r = a.dash("/api/runs"); print(t, r.get("total"), len(r.get("runs", [])))
    print(json.dumps(a.dash("/api/runs"))[:3000])
    print(json.dumps(a.dash("/api/overview"))[:3000])
    r = httpx.post(f"http://127.0.0.1:9101/api/run", json={}); print("POST /api/run", r.status_code, r.text[:300])
    r = httpx.get(f"http://127.0.0.1:9101/"); print("/", r.status_code, len(r.text))
finally:
    a.stop()
print(open(BB+"/logs/smoke_9100.log").read()[-2000:])
