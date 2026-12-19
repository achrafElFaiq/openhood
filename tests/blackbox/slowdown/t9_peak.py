"""Peak memory while the app is flooded: 5000 calls per run, and 1 MB bodies that are all different."""
from lib import *
import threading, random
async def blobs(port, n):
    it = iter(range(n)); rnd = random.Random(1)
    async def w():
        r, wr = await asyncio.open_connection("127.0.0.1", port)
        for i in it:
            b = b'{"text":"' + rnd.randbytes(500_000).hex().encode() + b'"}'
            wr.write(f"POST /blob HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: {len(b)}\r\n\r\n".encode() + b)
            h = await r.readuntil(b"\r\n\r\n"); await r.readexactly(int([x for x in h.lower().split(b"\r\n") if x.startswith(b"content-length")][0].split(b":")[1]))
        wr.close()
    await asyncio.gather(*[w() for _ in range(4)])
rows = []
for kind in ("5000 calls", "1 MB body"):
    for m, p in (("base", 20642), ("nosave", 20643), ("on", 20644)):
        s = Server(m, p, f"t9_{m}"); peak = [0]; stop = threading.Event(); pr = psutil.Process(s.p.pid)
        def watch():
            while not stop.wait(0.02): peak[0] = max(peak[0], pr.memory_info().rss / 1048576)
        th = threading.Thread(target=watch); th.start()
        try:
            t = time.perf_counter(); n = 100 if kind == "5000 calls" else 400
            if kind == "5000 calls": load(p, "/many?n=5000", n, 4)
            else: asyncio.run(blobs(p, n))
            t = time.perf_counter() - t; w = settle(s, 45); end = s.rss(); sv = None
            if m == "on": sv = sum(sqlite3.connect(f"file:{f}?mode=ro", uri=True).execute("select count(*) from run").fetchone()[0] for f in s.dbs()) - 1
            rows.append({"kind": kind, "mode": m, "requests": n, "seconds": round(t, 2), "peak_rss_mb": round(peak[0]), "rss_after_mb": round(end), "disk_mb": round(s.disk(), 1), "saved": sv, "settle_s": round(w, 2)})
            print(rows[-1], flush=True)
        finally: stop.set(); th.join(); s.stop()
add("t9_peak", rows)
