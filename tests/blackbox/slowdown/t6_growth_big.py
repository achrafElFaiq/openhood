"""Memory and disk with heavy runs: 100 calls per run, and different 100 KB bodies."""
from lib import *
import random
async def batch(port, kind, n, seed):
    rnd = random.Random(seed); left = [n]
    async def w():
        r, wr = await asyncio.open_connection("127.0.0.1", port)
        while left[0] > 0:
            left[0] -= 1
            if kind == "100 calls": msg = b"GET /many?n=100 HTTP/1.1\r\nHost: x\r\n\r\n"
            else:
                b = json.dumps({"text": rnd.randbytes(50000).hex()}).encode()
                msg = f"POST /blob HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: {len(b)}\r\n\r\n".encode() + b
            wr.write(msg); h = await r.readuntil(b"\r\n\r\n")
            await r.readexactly(int([x for x in h.lower().split(b"\r\n") if x.startswith(b"content-length")][0].split(b":")[1]))
        wr.close()
    await asyncio.gather(*[w() for _ in range(4)])
rows = []
for kind, n in [("100 calls", 600), ("100 KB body", 600)]:
    for m, p in [("base", 20633), ("on", 20634)]:
        s = Server(m, p, f"t6_{m}_{kind[-5:].strip().replace(' ', '_')}")
        try:
            for k in range(6):
                t = time.perf_counter(); asyncio.run(batch(p, kind, n, k)); t = time.perf_counter() - t; before = s.rss(); settle(s)
                row = {"kind": kind, "mode": m, "requests": (k + 1) * n, "seconds": round(t, 2), "rss_mb": round(before, 1), "rss_after_mb": round(s.rss(), 1), "disk_mb": round(s.disk(), 2)}
                rows.append(row); print(row, flush=True)
        finally: s.stop()
add("t6_growth_big", rows)
