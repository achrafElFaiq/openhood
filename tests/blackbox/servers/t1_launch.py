"""Every way to start one process: same answers with and without openhood, every call saved once, dashboard up."""
from common import *
S = Suite("launch")
G = ["-m", "gunicorn", "-k", "uvicorn.workers.UvicornWorker", "-w", "1", "--chdir", SHOP, "--no-control-socket"]
MODES = {
    "uvicorn, asyncio loop": lambda p: uvi(p, "--loop", "asyncio"),
    "uvicorn, uvloop": lambda p: uvi(p, "--loop", "uvloop"),
    "uvicorn, --factory": lambda p: uvi(p, "--factory", app="factory:create_app"),
    "uvicorn.run() in a script": lambda p: ["serve.py", "run", str(p)],
    "uvicorn.Server inside asyncio.run": lambda p: ["serve.py", "serve", str(p)],
    "uvicorn, --lifespan off": lambda p: uvi(p, "--lifespan", "off"),
    "uvicorn, --root-path /v1": lambda p: uvi(p, "--root-path", "/v1"),
    "uvicorn, --no-access-log --log-level critical": lambda p: uvi(p, "--no-access-log", "--log-level", "critical"),
    "gunicorn, 1 uvicorn worker": lambda p: [*G, "-b", f"127.0.0.1:{p}", "main:app"],
}
U = Upstream(20498)
def ask(port, factory):
    b = f"http://127.0.0.1:{port}"
    jobs = [(b + "/item/4",), (b + "/item/x",), (b + "/nothing",)]
    if not factory: jobs += [(b + "/order", {"n": 2}), (b + "/up/7",), (b + "/fail/1",), (b + "/stream/5",), (b + "/loop",)]
    return [http(*j) for j in jobs]

def one(i, name, make):
    port, dash, fac = 20400 + i * 2, 20401 + i * 2, "factory" in name
    a = S.start(make(port), f"m{i}plain", hood=False, UPSTREAM="http://127.0.0.1:20498"); ready = up(port)
    plain = ask(port, fac); a_code, a_t = S.stop(a)
    b = S.start(make(port), f"m{i}", dash=dash, UPSTREAM="http://127.0.0.1:20498"); ready = up(port) and ready
    base = f"http://127.0.0.1:{dash}"
    live = until(lambda: json.loads(http(base + "/api/live")[1])["live"], 10)
    time.sleep(1)
    with_ = ask(port, fac)
    want = ["/item/4", "/item/x"] + ([] if fac else ["/order", "/up/7", "/fail/1", "/stream/5"])
    got = [r for r in saved(b.data, len(want) + 1) if not r["path"].endswith("/loop")]
    d = dash_run(base, "/item/6")
    after = saved(b.data, 1, "%/item/6")
    printed = dashboards(S.log(b))
    code, t = S.stop(b)
    S.check(f"{name}: same answers as without openhood", plain, with_, ok=ready and plain == with_)
    S.check(f"{name}: dashboard printed and live", ([base], True), (printed, live), ok=live and base in printed, unspecified=("critical" in name and not printed))
    # a root path may or may not be part of the saved path: compare the end of it
    S.check(f"{name}: each call saved exactly once, with its status", sorted(zip(want, [200, 422, 200, 200, 500, 200])), sorted((r["path"].removeprefix("/v1"), r["status"]) for r in got if "nothing" not in r["path"]))
    it = next((r for r in got if r["path"].endswith("/item/4")), None)
    fn = [c.split(".")[-1] for c in calls(b.data, it["id"])] if it else None
    S.check(f"{name}: functions of a run", ["item", "truth", "price"], fn)
    S.check(f"{name}: Run from the dashboard works and is saved", (200, [("dashboard", 200)]), (d[0], [(r["source"], r["status"]) for r in after]))
    S.check(f"{name}: SIGTERM, same exit code as without, not much slower", (a_code, f"about {a_t}s"), (code, f"{t}s"), ok=code == a_code and t < a_t + 2)

try:
    with ThreadPoolExecutor(3) as ex: 
        for f in [ex.submit(one, i, n, m) for i, (n, m) in enumerate(MODES.items())]: f.result()
finally:
    S.done(); U.close()
