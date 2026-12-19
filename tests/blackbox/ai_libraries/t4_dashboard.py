"""Runs started the way the dashboard does (POST /api/run, then /api/run?id=), alone and while other clients call the app."""
import base64, re, threading
from common import *
from cases import cases
with Env("t4", 20280, args=("--loop", "asyncio")) as e:
    c = ready(e); D = f"http://127.0.0.1:{e.dash}"; rt = {r["full_path"]: i for i, r in enumerate(c.get(D + "/api/routes").json()["routes"])}
    def go(path, body, stop_after=None):
        p, _, q = path.partition("?"); tpl = re.sub(r"/human/[^/]+", "/human/{thread}", p)
        i = c.post(D + "/api/run", json={"route": f"route:{rt[tpl]}", "method": "POST", "path": p, "query": q, "headers": [["content-type", "application/json"]], "body": base64.b64encode(json.dumps(body).encode()).decode() if body else ""}).json()["id"]
        ev, t = [], time.time()
        while time.time() - t < 30:
            x = c.get(D + f"/api/run?id={i}&since={len(ev)}").json(); ev += x["events"]
            if x["done"]: break
            if stop_after and time.time() - t > stop_after: c.post(D + "/api/cancel", json={"id": i}); stop_after = None
            time.sleep(.03)
        return ev, x["done"]
    started = lambda ev: {k: sum(q.get("t") == "start" and q.get("name", "").split(".")[-1] == k for q in ev) for k in {q.get("name", "").split(".")[-1] for q in ev if q.get("t") == "start"}}
    def answer(ev): return next((q for q in ev if q.get("t") not in ("start",) and "status" in q and "body" in q), {})
    n = 0
    for busy in (False, True):
        stop = threading.Event()
        def noise(k):
            with httpx.Client(timeout=30, trust_env=False) as h:
                j = 0
                while not stop.is_set():
                    j += 1; path, body, *_ = cases(f"MKnoise{k}i{j}")[(k * 5 + j) % 30]; h.post(f"http://127.0.0.1:{e.app}{path}", json=body)
        ths = [threading.Thread(target=noise, args=(k,)) for k in range(12 if busy else 0)]; [t.start() for t in ths]
        tag = "while 12 clients call" if busy else "alone"
        for k in (1, 2, 5, 12, 19, 20, 24, 28, 32, 33, 34):
            m = f"MKd{int(busy)}x{k}"; path, body, fns, ext, http = cases(m)[k]
            ev, done = go(path, body); off = c.post(f"http://127.0.0.1:{e.plain}{path}", json=body); a = answer(ev)
            if n == 0: print("event kinds:", sorted({q.get("t") for q in ev}), str(a)[:300])
            n += 1; N = f"dashboard {tag}: {path}"
            check(f"{N}: done, status", (True, off.status_code), (done, a.get("status")))
            check(f"{N}: body", off.text, a.get("body"))
            check(f"{N}: cards", dict(sorted(fns.items())), dict(sorted(started(ev).items())))
            check(f"{N}: nothing of another request", False, "MKnoise" in json.dumps(ev))
        stop.set(); [t.join() for t in ths]
    ev, done = go("/openai/stream", {"prompt": "MKstop " + "w " * 60 + "[gap=0.1]"}, stop_after=1.0)
    time.sleep(2); rs = load(e); mine = [r for r in rs if r["source"] == "dashboard"]
    check("dashboard: runs saved with source dashboard", n + 1, len(mine))
    check("dashboard: Stop ends a stream, saved as stopped", (True, 1), (done, mine[-1]["stopped"]))
    check("dashboard: saved graph of the last run has the streaming function", True, "astream" in names(mine[-1]))
    check("dashboard: keys nowhere in the saved files", [], leaked(e))
save("t4")
