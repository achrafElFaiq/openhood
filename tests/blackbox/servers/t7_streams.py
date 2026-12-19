"""Long-lived connections: streams and WebSockets, compared with the same app without openhood."""
from common import *
import asyncio, hashlib, socket
from http.client import HTTPConnection
import websockets
S = Suite("streams")
FLOW = os.path.join(HERE, "apps", "flow")
u = lambda port, path: f"http://127.0.0.1:{port}{path}"
W = lambda port, path: websockets.connect(f"ws://127.0.0.1:{port}{path}", proxy=None, max_size=None, ping_interval=None)
def servers(tag, port, *more):
    ps = [S.start(uvi(port + 2 * h, *more), f"{tag}{h}", cwd=FLOW, dash=port + 1 + 2 * h, hood=bool(h)) for h in (0, 1)]
    for h in (0, 1): up(port + 2 * h)
    time.sleep(3.5); return ps
def rss(p): return round(psutil.Process(p.pid).memory_info().rss / 1e6)

def chunks(port, path, stop_after=None):
    """(bytes of each read with its arrival time, how it ended)"""
    c = HTTPConnection("127.0.0.1", port, timeout=20); c.request("GET", path); r = c.getresponse(); t0 = time.time(); got = []
    try:
        while True:
            b = r.read1(65536)
            if not b: return got, "end"
            got.append((round(time.time() - t0, 2), b))
            if stop_after and len(got) >= stop_after: c.sock.shutdown(socket.SHUT_RDWR) if c.sock else None; r.close(); c.close(); return got, "left"
    except Exception as e: return got, type(e).__name__

def stream_side():
    a, b = servers("st", 20400)
    res = []
    for p, port in ((a, 20400), (b, 20402)):
        x = {}
        g, end = chunks(port, "/ticks/10?gap=0.1"); x["text"] = b"".join(z for _, z in g).decode(); x["end"] = end
        late = (g[0][0], g[-1][0], len(g))
        g, end = chunks(port, "/ticks/10?gap=0.02&bad=4"); x["broken"] = (b"".join(z for _, z in g).decode(), end)
        g, end = chunks(port, "/ticks/100000?gap=0.01", stop_after=5); time.sleep(1); x["left early: generator closed"] = len(S.truth(p, "closed")) == 3
        x["head/405"] = http(u(port, "/ticks/3"), method="HEAD")[0]
        before = rss(p); h = hashlib.sha256(); n = 0
        c = HTTPConnection("127.0.0.1", port, timeout=60); c.request("GET", "/ticks/3000?size=65536"); r = c.getresponse()
        while d := r.read1(1 << 20): h.update(d); n += len(d)
        grown = rss(p) - before; x["200 MB"] = (n, h.hexdigest()[:12])
        with ThreadPoolExecutor(30) as ex: t = time.time(); y = list(ex.map(lambda i: b"".join(z for _, z in chunks(port, f"/ticks/{20 + i}?gap=0.02")[0]).decode().count(";"), range(30))); x["30 at once"] = y
        res.append((x, late, grown, round(time.time() - t, 2)))
    (xa, la, ga, ta), (xb, lb, gb, tb) = res
    S.check("streams: clients get the same (whole, broken midway, left early, 200 MB, 30 at once)", xa, xb)
    S.check("streams: pieces arrive as they are made, not held back", f"first {la[0]} s, last {la[1]} s, {la[2]} pieces", f"first {lb[0]} s, last {lb[1]} s, {lb[2]} pieces", ok=lb[0] < 0.15 and lb[2] == la[2])
    S.check("200 MB stream: memory grows by less than 100 MB more than without", f"+{ga} MB", f"+{gb} MB", ok=gb < ga + 100)
    time.sleep(1); rs = runs(b.data, "/ticks%"); by = lambda p: [r for r in rs if r["path"] == p]
    tr = Counter(n for _, n, _ in S.truth(b, "ticks")); S.check("streams: each call saved once", dict(tr), dict(Counter(int(r["path"][7:]) for r in rs if r["status"] != 405)))
    r = by("/ticks/100000"); S.check("a stream the client left is saved as stopped", [(200, 1)], [(x["status"], x["stopped"]) for x in r])
    big = by("/ticks/3000"); S.check("200 MB stream: size saved", [196608000], [x["output_size"] for x in big])
    S.check("200 MB stream: database stays small", "< 20 MB", f"{os.path.getsize(dbs(b.data)[0]) / 1e6:.1f} MB", ok=os.path.getsize(dbs(b.data)[0]) < 20e6)
    e = q(dbs(b.data)[0], "select e.exception, e.escaped, r.status, r.output_id is not null o from error e join run r on r.id=e.run_id where r.path='/ticks/10'")
    S.check("a stream that breaks midway: its error is saved, not handled", [("RuntimeError", 1)], [(x["exception"], x["escaped"]) for x in e])
    # stopped from the dashboard
    base = "http://127.0.0.1:20403"; n0 = len(S.truth(b, "closed"))
    i = json.loads(http(base + "/api/run", {"route": "x", "method": "GET", "path": "/ticks/5000", "query": "gap=0.02", "headers": [], "body": ""})[1])["id"]; time.sleep(1)
    http(base + "/api/cancel", {"id": i}); closed = until(lambda: len(S.truth(b, "closed")) == n0 + 1, 5); r = saved(b.data, 1, "/ticks/5000")
    S.check("Stop in the dashboard during a stream: the app's stream is closed, the run saved as stopped", (True, [("dashboard", 1)]), (closed, [(x["source"], x["stopped"]) for x in r]))
    # stop the server while a stream is open
    res = []
    for p, port in ((a, 20400), (b, 20402)):
        with ThreadPoolExecutor(1) as ex:
            f = ex.submit(chunks, port, "/ticks/75?gap=0.02"); time.sleep(.5); c = S.stop(p); g, end = f.result(); res.append((c, b"".join(z for _, z in g).decode().count(";"), end))
    S.check("SIGTERM with a stream open: it ends normally, same exit code", res[0], res[1], ok=res[0][1:] == res[1][1:] and res[0][0][0] == res[1][0][0] and res[1][0][1] < res[0][0][1] + 2)
    S.check("SIGTERM with a stream open: the stream is saved", [(200, 0)], [(r["status"], r["stopped"]) for r in runs(b.data, "/ticks/75")])

async def ws_client(port):
    x = {}
    async with W(port, "/ws/1") as c:
        out = []
        for i in range(200): await c.send(f"héllo {i}"); out.append(await c.recv())
        await c.send(bytes(range(256)) * 400); out.append(hashlib.sha256(await c.recv()).hexdigest())
        x["echo"] = hashlib.sha256(repr(out).encode()).hexdigest()[:12]
    async with W(port, "/ws/2") as c:
        await c.send("bye")
        try: await c.recv()
        except websockets.ConnectionClosed as e: x["server closes"] = (e.rcvd.code, e.rcvd.reason)
    async with W(port, "/ws/3") as c:
        await c.send("crash")
        try: await c.recv()
        except websockets.ConnectionClosed as e: x["handler crashes"] = e.rcvd.code if e.rcvd else None
    try:
        async with W(port, "/refuse"): x["refused"] = "open"
    except Exception as e: x["refused"] = str(e)
    c = await W(port, "/ws/4"); await c.send("a"); await c.recv(); c.transport.abort()      # the client vanishes
    async def many_(i):
        async with W(port, f"/ws/{100 + i}") as c:
            r = []
            for j in range(20): await c.send(f"{i}-{j}x"); r.append(await c.recv()); await asyncio.sleep(0.02)
            return r == [f"{i}-{j}X" for j in range(20)]
    x["50 at once, no mixing"] = all(await asyncio.gather(*(many_(i) for i in range(50))))
    return x

async def long_ws(port, p, data):
    """One connection, 8000 messages, other calls beside it"""
    async with W(port, "/ws/9") as c:
        before = rss(p); t = time.time()
        for i in range(8000): await c.send("m"); await c.recv()
        took = time.time() - t; grown = rss(p) - before; beside = None
        if data:
            await asyncio.to_thread(http, u(port, "/plain/5")); await asyncio.sleep(1)
            beside = (len(runs(data, "/plain/5")), len(runs(data, "/ws/9")))
    return round(took, 2), grown, beside

def ws_side(impl, port):
    a, b = servers("ws_" + impl, port, "--ws", impl)
    xa, xb = asyncio.run(ws_client(port)), asyncio.run(ws_client(port + 2)); time.sleep(1.5)
    S.check(f"WebSocket ({impl}): same for clients (echo, closes, crash, refusal, client vanishing, 50 at once)", xa, xb)
    want = Counter({f"/ws/{i}": 1 for i in (1, 2, 3, 4, *range(100, 150))}); got = Counter(r["path"] for r in runs(b.data, "/ws%"))
    S.check(f"WebSocket ({impl}): each finished connection saved once", dict(want), dict(got))
    rs = runs(b.data, "/ws/1"); S.check(f"WebSocket ({impl}): what is saved for one connection", "Messages (label); status not documented", [(r["status"], r["stopped"], r["output_label"], (r["input"] or "")[:80], (r["output"] or "")[:80]) for r in rs], unspecified=True)
    sh = sum(x.endswith("shout") for x in calls(b.data, rs[0]["id"])) if rs else None
    S.check(f"WebSocket ({impl}): functions of a connection, 200 calls of shout()", 200, sh)
    e = q(dbs(b.data)[0], "select exception, escaped from error e join run r on r.id=e.run_id where r.path='/ws/3' and exception='RuntimeError'")
    S.check(f"WebSocket ({impl}): the crash is saved as an error not handled", [("RuntimeError", 1)], [(x["exception"], x["escaped"]) for x in e])
    la, lb = asyncio.run(long_ws(port, a, None)), asyncio.run(long_ws(port + 2, b, b.data)); time.sleep(2)
    r = runs(b.data, "/ws/9"); total = sum(1 for k in S.truth(b, "ws", "wsclose") if k[1] in (9, 8000)) + 8000 + 1      # ws(), truth() twice, shout() 8000 times
    n = len(calls(b.data, r[0]["id"])) if r else 0
    S.check(f"WebSocket ({impl}): 8000 messages on one connection: first 5000 function calls kept, the rest counted", (1, 5000, total - 5000), (len(r), n, r[0]["dropped"] if r else None))
    S.check(f"WebSocket ({impl}): 8000 messages: memory", f"+{la[1]} MB, {la[0]} s", f"+{lb[1]} MB, {lb[0]} s", ok=lb[1] < la[1] + 100)
    S.check(f"WebSocket ({impl}): another call is saved while the connection is open", 1, lb[2][0])
    S.check(f"WebSocket ({impl}): the connection itself is not listed until it ends", "not documented", f"{lb[2][1]} saved while open", unspecified=True)
    async def open_stop(p, port):
        async with W(port, "/ws/60") as c:
            await c.send("a"); await c.recv(); r = await asyncio.to_thread(S.stop, p)
            try: await c.recv()
            except websockets.ConnectionClosed as e: return r, e.rcvd.code if e.rcvd else None
    ra, rb = asyncio.run(open_stop(a, port)), asyncio.run(open_stop(b, port + 2))
    S.check(f"WebSocket ({impl}): SIGTERM with a connection open: same close code and exit code", ra, rb, ok=ra[1] == rb[1] and ra[0][0] == rb[0][0] and rb[0][1] < ra[0][1] + 2)
    S.check(f"WebSocket ({impl}): the connection open at SIGTERM is saved", 1, len(runs(b.data, "/ws/60")))
try:
    with ThreadPoolExecutor(3) as ex:
        for f in [ex.submit(stream_side), ex.submit(ws_side, "websockets", 20410), ex.submit(ws_side, "websockets-sansio", 20420)]: f.result()
finally: S.done()
