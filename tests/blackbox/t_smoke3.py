from harness import *
import httpx, json
a = App(BB+"/apps/smoke", "smoke", 9100, 9101).start()
try:
    print(json.dumps(a.dash("/api/saved", id=3), indent=0)[:6000])
    print("=== function"); print(json.dumps(a.dash("/api/function", id="smoke.double", route=1))[:3000])
    print("=== known"); print(json.dumps(a.dash("/api/known", route=1))[:2000])
finally:
    a.stop()
