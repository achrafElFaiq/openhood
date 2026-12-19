import asyncio, http.client, json, os, shutil, signal, socket, sqlite3, statistics as st, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
PY = os.environ.get("PERF_PY", sys.executable)
OUT = HERE / "out"; OUT.mkdir(exist_ok=True)

class Server:
    def __init__(s, mode, port, name, target="app:app", cwd=None, env=None, fresh=True):
        s.mode, s.port, s.dash = mode, port, port + 50
        s.data = HERE / "data" / name
        if fresh: shutil.rmtree(s.data, ignore_errors=True)
        s.data.mkdir(parents=True, exist_ok=True)
        e = {**os.environ, "PERF_MODE": mode, "PERF_DASH": str(s.dash), "OPENHOOD_DATA": str(s.data), "PYTHONDONTWRITEBYTECODE": "1", **(env or {})}
        e.pop("OPENHOOD", None)
        if mode == "off": e["OPENHOOD"] = "0"
        s.logpath = OUT / f"{name}.log"; s.log = open(s.logpath, "w")
        s.t0 = time.perf_counter()
        s.p = subprocess.Popen([PY, "-m", "uvicorn", target, "--host", "127.0.0.1", "--port", str(port), "--no-access-log"],
                               cwd=cwd or HERE / "app", env=e, stdout=s.log, stderr=subprocess.STDOUT)
        while True:
            try:
                if req(port, "/health")[0] == 200: break
            except OSError: pass
            if s.p.poll() is not None: raise RuntimeError(s.logpath.read_text()[-2000:])
            if time.perf_counter() - s.t0 > 60: s.stop(); raise RuntimeError("no start")
            time.sleep(0.005)
        s.ready = time.perf_counter() - s.t0
    def rss(s): return int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(s.p.pid)])) / 1024
    def cpu(s):
        t = subprocess.check_output(["ps", "-o", "time=", "-p", str(s.p.pid)], text=True).strip()
        r = 0
        for x in t.split(":"): r = r * 60 + float(x)
        return r
    def disk(s): return sum(f.stat().st_size for f in s.data.rglob("*") if f.is_file()) / 1e6
    def dbs(s): return [f for f in s.data.rglob("*") if f.is_file() and f.open("rb").read(15) == b"SQLite format 3"]
    def stop(s):
        t = time.perf_counter()
        if s.p.poll() is None:
            s.p.send_signal(signal.SIGTERM)
            try: s.p.wait(60)
            except subprocess.TimeoutExpired: s.killed = True; s.p.kill(); s.p.wait()
        s.log.close(); return time.perf_counter() - t

def req(port, path, body=None, timeout=60):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    c.request("POST" if body is not None else "GET", path, body, {"content-type": "application/json"} if body is not None else {})
    r = c.getresponse(); d = r.read(); c.close(); return r.status, d

async def _load(port, path, n, conc, body=None):
    b = body or b""
    head = f"{'POST' if body else 'GET'} {path} HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: {len(b)}\r\n\r\n".encode() + b
    lat, bodies, left = [], set(), [n]
    async def w():
        r, wr = await asyncio.open_connection("127.0.0.1", port)
        while left[0] > 0:
            left[0] -= 1
            t = time.perf_counter(); wr.write(head); await wr.drain()
            h = await r.readuntil(b"\r\n\r\n")
            ln = int([x for x in h.lower().split(b"\r\n") if x.startswith(b"content-length")][0].split(b":")[1])
            d = await r.readexactly(ln); lat.append((time.perf_counter() - t) * 1e3); bodies.add(h[9:12] + b" " + d)
        wr.close()
    t = time.perf_counter(); await asyncio.gather(*[w() for _ in range(conc)])
    return lat, n / (time.perf_counter() - t), bodies
def load(*a, **k): return asyncio.run(_load(*a, **k))

def q(v, p): v = sorted(v); return v[min(len(v) - 1, int(p * len(v)))]
def spread(v): return f"{st.median(v):.2f} [{min(v):.2f}-{max(v):.2f}]"
def add(name, rows):
    (OUT / f"{name}.json").write_text(json.dumps(rows, indent=1))

import psutil
def settle(s, limit=20):
    """Wait until background work (saving) of this server is over. Returns seconds waited."""
    p = psutil.Process(s.p.pid); t = time.perf_counter(); last = sum(p.cpu_times()[:2])
    while time.perf_counter() - t < limit:
        time.sleep(0.15); c = sum(p.cpu_times()[:2])
        if c - last < 0.004: break
        last = c
    return time.perf_counter() - t - 0.15

def compare(name, cases, modes, ports, rounds):
    """cases: (label, path, n, conc, body). Same order of cases, modes rotated each round."""
    S = {m: Server(m, p, f"{name}_{m}") for m, p in zip(modes, ports)}
    res, same = {}, {}
    try:
        for c in cases:
            for m in modes: load(S[m].port, c[1], max(3, c[2] // 10), 1, c[4]); settle(S[m])
        for r in range(rounds):
            for c in cases:
                for k in range(len(modes)):
                    m = modes[(k + r) % len(modes)]
                    lat, rps, bodies = load(S[m].port, c[1], c[2], c[3], c[4])
                    w = settle(S[m])
                    res.setdefault((c[0], m), []).append((st.median(lat), q(lat, .95), rps, w))
                    same.setdefault(c[0], {}).setdefault(m, set()).update(bodies)
    finally:
        for s in S.values(): s.stop()
    rows = []
    for c in cases:
        base = [x[0] for x in res[c[0], modes[0]]]
        ok = all(v == same[c[0]][modes[0]] for v in same[c[0]].values())
        for m in modes:
            v = res[c[0], m]; d = [a[0] - b for a, b in zip(v, base)]
            rows.append({"case": c[0], "mode": m, "p50_ms": spread([x[0] for x in v]), "p95_ms": spread([x[1] for x in v]),
                         "added_ms": spread(d), "rps": spread([x[2] for x in v]), "settle_s": spread([x[3] for x in v]), "same_answers": ok,
                         "base": st.median(base), "p50": st.median([x[0] for x in v]), "added": st.median(d), "rps50": st.median([x[2] for x in v])})
            print(f"{c[0]:22}{m:7} p50 {rows[-1]['p50_ms']:26} p95 {rows[-1]['p95_ms']:26} added {rows[-1]['added_ms']:26} rps {rows[-1]['rps']:30} after {st.median([x[3] for x in v]):.2f}s same={ok}", flush=True)
    add(name, rows)
