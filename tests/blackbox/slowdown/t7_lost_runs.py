"""Every call must be saved as a run. Sends bursts (one client, one at a time) then paced traffic, and counts saved runs."""
from lib import *
def saved(s):
    n = 0
    for f in s.dbs():
        c = sqlite3.connect(f"file:{f}?mode=ro", uri=True); n += c.execute("select count(*) from run join route on route.id=route_id where route.path='/zero'").fetchone()[0]; c.close()
    return n
def final(s):
    last = -1
    while (n := saved(s)) != last: last = n; time.sleep(1)
    return n
async def paced(port, rate, secs):
    r, w = await asyncio.open_connection("127.0.0.1", port); t = time.perf_counter(); n = int(rate * secs)
    for i in range(n):
        d = t + i / rate - time.perf_counter()
        if d > 0: await asyncio.sleep(d)
        w.write(b"GET /zero HTTP/1.1\r\nHost: x\r\n\r\n"); h = await r.readuntil(b"\r\n\r\n"); await r.readexactly(11)
    w.close(); return n, n / (time.perf_counter() - t)
rows = []
for rep in range(3):
    for n in (500, 1000, 1500, 3000):
        s = Server("on", 20640, "t7")
        try:
            lat, rps, _ = load(20640, "/zero", n, 1); got = final(s)
            row = {"kind": "burst", "sent": n, "per_s": round(rps), "saved": got, "run": rep + 1, "printed": [l for l in s.logpath.read_text().splitlines() if not l.startswith("INFO")]}
        finally: s.stop()
        rows.append(row); print(row, flush=True)
for rate in (300, 700, 1000):
    s = Server("on", 20640, "t7")
    try: n, real = asyncio.run(paced(20640, rate, 8)); got = final(s)
    finally: s.stop()
    row = {"kind": "paced 8 s", "sent": n, "per_s": round(real), "saved": got}; rows.append(row); print(row, flush=True)
add("t7_lost_runs", rows)
