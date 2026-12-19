from harness import *
import json
fk = start_fakes()
a = App(BB+"/apps/core", "core", 9102, 9103).start().ready()
try:
    for p in ["/ext/httpx_sync?rid=R1", "/ext/socket?rid=R2", "/ext/auth?rid=R3", "/ext/c?rid=R4", "/ext/gzip"]:
        print(p, httpx.get(a.url(p)).text)
    time.sleep(1)
    rr = a.dash("/api/runs"); print(str(rr)[:500]); runs = rr["runs"]
    for r in runs: print(r["path"], r["external"], r["errors"])
    for r in runs:
        s = a.dash("/api/saved", id=r["id"])
        print("====", r["path"]); print(json.dumps(s["external"], indent=0)[:2500])
        for c in s["calls"]:
            print(" call", c["qualname"], {k: v for k, v in (c.get("detail") or {}).items() if k not in ("seen","texts","vars","spans","own")})
finally:
    a.stop()
    if fk: fk.terminate()
