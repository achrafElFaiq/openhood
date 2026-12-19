"""Several workers: uvicorn --workers 3, gunicorn -w 3, gunicorn --preload. Load, then a worker dies, then gunicorn reloads."""
from common import *
S = Suite("workers")
U = Upstream(20497)
G = ["-m", "gunicorn", "-k", "uvicorn.workers.UvicornWorker", "-w", "3", "--chdir", SHOP, "--no-control-socket"]
MODES = {
    "uvicorn --workers 3": lambda p: uvi(p, "--workers", "3"),
    "gunicorn -w 3": lambda p: [*G, "-b", f"127.0.0.1:{p}", "main:app"],
    "gunicorn -w 3 --preload": lambda p: [*G, "--preload", "-b", f"127.0.0.1:{p}", "main:app"],
}
N = 240
def jobs(port, lo, n):
    b = f"http://127.0.0.1:{port}"
    return [(b + f"/item/{i}",) if i % 4 == 0 else (b + "/order", {"n": i}) if i % 4 == 1 else (b + f"/up/{i}",) if i % 4 == 2 else (b + f"/stream/3?gap=0.005",) for i in range(lo, lo + n)]
def key(r):
    return r["path"] if r["path"] != "/order" else "/order " + str(json.loads(r["input"])["body"]["n"])
def want(lo, n):
    return Counter(f"/item/{i}" if i % 4 == 0 else f"/order {i}" if i % 4 == 1 else f"/up/{i}" if i % 4 == 2 else "/stream/3" for i in range(lo, lo + n))
def diff(w, g): return {"missing": dict(list((w - g).items())[:8]), "extra": dict(list((g - w).items())[:8]), "n": (sum(w.values()), sum(g.values()))}
NONE = {"missing": {}, "extra": {}, "n": (N, N)}

def one(i, name, make):
    port, dash = 20420 + i * 3, 20421 + i * 3
    a = S.start(make(port), f"w{i}plain", hood=False, UPSTREAM="http://127.0.0.1:20497"); up(port); until(lambda: len(S.truth(a, "startup")) == 3)
    plain = many(jobs(port, 0, N)); ca, ta = S.stop(a)
    b = S.start(make(port), f"w{i}", dash=dash, UPSTREAM="http://127.0.0.1:20497"); up(port); until(lambda: len(S.truth(b, "startup")) == 3)
    base = f"http://127.0.0.1:{dash}"
    time.sleep(3)
    printed = dashboards(S.log(b))
    alive = {u: until(lambda: json.loads(http(u + "/api/live", timeout=3)[1])["live"], 5) for u in printed}
    S.check(f"{name}: the dashboard is at the port asked for", True, (alive.get(base), printed), ok=alive.get(base))
    S.check(f"{name}: every printed address answers", "all live", alive, ok=printed and all(alive.values()))
    with_ = many(jobs(port, 0, N))
    S.check(f"{name}: {N} concurrent calls, same answers as without openhood", "same", "same" if plain == with_ else [x for x in zip(plain, with_) if x[0] != x[1]][:3])
    pids = {p for k, _, p in S.truth(b, "item", "order", "up", "stream")}
    S.check(f"{name}: the load reached several workers (validity of this test)", "> 1", len(pids), ok=len(pids) > 1)
    real = lambda: [r for r in runs(b.data) if r["route"] != "/loop"]
    until(lambda: len(real()) >= N, 15); time.sleep(.5); rs = real()
    S.check(f"{name}: each call saved exactly once", NONE, diff(want(0, N), Counter(map(key, rs))))
    S.check(f"{name}: one database, healthy", [["ok"]], [list(x.values()) for d in dbs(b.data) for x in q(d, "pragma integrity_check")])
    bad = [(r["path"], r["input"], r["output"]) for r in rs if r["path"].startswith("/item") and json.loads(r["output"])["price"] != int(r["path"][6:]) * 3 or r["path"] == "/order" and json.loads(r["output"])["next"] != json.loads(r["input"])["body"]["n"] + 1]
    S.check(f"{name}: no answer saved under another call", [], bad[:3])
    S.check(f"{name}: functions followed in every run", N, sum(r["traced"] for r in rs))
    seen = until(lambda: (lambda x: x if len(x) == 100 else None)(json.loads(http(base + "/api/runs?only=all&route=0")[1])["runs"]), 5) or []
    S.check(f"{name}: the dashboard lists runs of every worker (newest 100 = the newest 100 saved)", "same ids", "same ids" if [x["id"] for x in seen] == [r["id"] for r in runs(b.data)][::-1][:100] else [x["id"] for x in seen][:5])
    d = dash_run(base, "/item/5000"); r = saved(b.data, 1, "/item/5000")
    S.check(f"{name}: Run from the dashboard", (200, [("dashboard", 200)]), (d[0], [(x["source"], x["status"]) for x in r]))

    # a worker is killed: the server starts another one
    start = len(S.truth(b, "startup"))
    victim = next(p for k, n, p in S.truth(b, "item") if n == 5000); family(b)
    os.kill(victim, signal.SIGKILL)
    back = until(lambda: len(S.truth(b, "startup")) > start, 15); up(port); time.sleep(3)
    ans = many(jobs(port, 1000, N))
    S.check(f"{name}: after that kill, the app answers everything", {200: N}, dict(Counter(x[0] for x in ans)))
    until(lambda: len(real()) >= 2 * N + 1, 15); time.sleep(.5)
    got = Counter(map(key, [r for r in real()][N + 1:]))
    S.check(f"{name}: after the worker that had the dashboard port was killed, calls are still saved", NONE, diff(want(1000, N), got), ok=back and diff(want(1000, N), got) == NONE)
    live = until(lambda: json.loads(http(base + "/api/live", timeout=3)[1])["live"], 8)
    S.check(f"{name}: after that worker was killed, the dashboard is still at its address", True, live)
    if "gunicorn" in name:
        start = len(S.truth(b, "startup"))
        b.send_signal(signal.SIGHUP)
        until(lambda: len(S.truth(b, "startup")) >= start + 3, 20); time.sleep(3)
        base_n = len(real()); ans = many(jobs(port, 2000, N))
        S.check(f"{name}: after a reload (HUP), the app answers everything", {200: N}, dict(Counter(x[0] for x in ans)))
        until(lambda: len(real()) >= base_n + N, 15); time.sleep(.5)
        got = Counter(map(key, real()[base_n:]))
        S.check(f"{name}: after a reload (HUP), calls are still saved", NONE, diff(want(2000, N), got))
        live = until(lambda: json.loads(http(base + "/api/live", timeout=3)[1])["live"], 8)
        S.check(f"{name}: after a reload (HUP), the dashboard is at its address", "at its address, or (port taken) at a printed one", (live, dashboards(S.log(b))), ok=live, unspecified=not live)
    cb, tb = S.stop(b)
    S.check(f"{name}: SIGTERM stops everything, same exit code", (ca, "no process left"), (cb, f"{tb}s vs {ta}s", [k.pid for k in family(b)] or "no process left"), ok=cb == ca and tb < ta + 3)

try:
    with ThreadPoolExecutor(3) as ex:
        for f in [ex.submit(one, i, n, m) for i, (n, m) in enumerate(MODES.items()) if not os.environ.get("ONLY") or os.environ["ONLY"] == str(i)]: f.result()
finally:
    S.done(); U.close()
