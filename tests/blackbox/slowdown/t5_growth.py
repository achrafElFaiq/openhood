"""Memory and disk over 24,000 different requests (documented limit: 10,000 runs kept)."""
from lib import *
N, STEP = 24000, 2000
def runs(s):
    out = 0
    for f in s.dbs():
        c = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
        out += c.execute("select count(*) from run").fetchone()[0]; c.close()
    return out
async def batch(port, a, b):
    it = iter(range(a, b)); lat = []; bad = 0
    async def w():
        nonlocal bad
        r, wr = await asyncio.open_connection("127.0.0.1", port)
        for i in it:
            t = time.perf_counter(); wr.write(f"GET /few?x={i} HTTP/1.1\r\nHost: x\r\n\r\n".encode())
            h = await r.readuntil(b"\r\n\r\n"); ln = int([x for x in h.lower().split(b"\r\n") if x.startswith(b"content-length")][0].split(b":")[1])
            d = await r.readexactly(ln); lat.append((time.perf_counter() - t) * 1e3)
            bad += json.loads(d) != {"v": i + 3}
        wr.close()
    await asyncio.gather(*[w() for _ in range(4)])
    return st.median(lat), q(lat, .99), bad
rows = []
for m, p in [("base", 20630), ("nosave", 20631), ("on", 20632)]:
    s = Server(m, p, f"t5_{m}")
    try:
        for a in range(0, N, STEP):
            p50, p99, bad = asyncio.run(batch(p, a, a + STEP)); w = settle(s)
            row = {"mode": m, "requests": a + STEP, "p50_ms": round(p50, 2), "p99_ms": round(p99, 2), "wrong": bad, "rss_mb": round(s.rss(), 1), "disk_mb": round(s.disk(), 2), "runs_saved": runs(s) if m == "on" else None, "settle_s": round(w, 2)}
            rows.append(row); print(row, flush=True)
    finally: s.stop()
add("t5_growth", rows)
