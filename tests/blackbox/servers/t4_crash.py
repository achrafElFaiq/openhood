"""Crashes, kills, stops and restarts."""
from common import *
S = Suite("crash")
B = "http://127.0.0.1:%d"
def both(tag, port, f, **kw):
    """The same scenario without, then with openhood"""
    return [f(S.start(uvi(port), f"{tag}{h}", dash=port + 1, hood=h, **kw), port) for h in (False, True)]
integrity = lambda p: [x["integrity_check"] for d in dbs(p.data) for x in q(d, "pragma integrity_check")]

def die(port):
    def f(p, port):
        up(port); time.sleep(1); http(B % port + "/item/1"); time.sleep(1); r = http(B % port + "/die/1"); code = until(lambda: p.poll() is not None, 5) and p.returncode; return p, (r[0], code)
    (a, ra), (b, rb) = both("die", port, f)
    S.check("a handler kills the process: same for the client, same exit code", ra, rb)
    S.check("a run finished 1 s before the crash is kept", 1, len(runs(b.data, "/item/1")))
    S.check("the run that killed the process", "not documented", [(r["path"], r["status"]) for r in runs(b.data, "/die%")], unspecified=True)
    b2 = S.start(uvi(port), "dieTrue", dash=port + 1); up(port); time.sleep(1); http(B % port + "/item/2")
    S.check("restart after the crash: old and new runs together, database healthy", (["/item/1", "/item/2"], ["ok"]), ([r["path"] for r in saved(b2.data, 2, "/item/%")], integrity(b2)))
    ids = [x["path"] for x in json.loads(http(f"http://127.0.0.1:{port+1}/api/runs?only=all&route=0")[1])["runs"]]
    S.check("restart: the dashboard shows the runs from before", True, "/item/1" in ids and "/item/2" in ids)
    S.stop(b2)

def killed(port):
    lost, health, again = [], [], []
    data = S.path("killed.data"); total = 0
    for i in range(6):
        p = S.start(uvi(port), "killed", dash=port + 1, data=data); up(port); time.sleep(4)
        js = [(B % port + f"/item/{i * 1000 + j}",) for j in range(60)]
        if i < 3:      # everything answered, killed at once
            n = sum(x[0] == 200 for x in many(js)); S.stop(p, signal.SIGKILL); lost.append(n - len([r for r in runs(data, "/item/%") if i * 1000 <= int(r["path"][6:]) < (i + 1) * 1000]))
        else:          # killed under load
            with ThreadPoolExecutor(1) as ex:
                f = ex.submit(many, js * 5, 8); time.sleep(0.15 + i * 0.03); S.stop(p, signal.SIGKILL); f.result()
        health += integrity(p)
    p = S.start(uvi(port), "killed", dash=port + 1, data=data); up(port); time.sleep(1); http(B % port + "/item/99999")
    r = saved(data, 1, "/item/99999")
    S.check("SIGKILL 6 times, 3 under load: the database stays healthy", ["ok"] * 6, health)
    S.check("after 6 kills the app still saves", 1, len(r))
    S.check("calls lost when killed right after the last of 60 answers (3 tries)", "not documented", lost, unspecified=True)
    half = q(dbs(data)[0], "select count(*) n from run where route_id in (select id from route where path='/item/{n}') and status=200 and traced=1 and id not in (select run_id from call)")[0]["n"]
    S.check("no run saved without its functions after the kills", 0, half); S.stop(p)

def stops(port, sig, name):
    def f(p, port):
        up(port); time.sleep(4); ans = many([(B % port + f"/item/{j}",) for j in range(100)]); r = S.stop(p, sig); S.check(f"{p.tag}: valid test, 100 answers received", 100, sum(x[0] == 200 for x in ans)); return (p, *r)
    (a, ca, ta), (b, cb, tb) = both(name, port, f)
    S.check(f"{name} right after 100 answers: same exit code and about the same time", (ca, f"{ta}s"), (cb, f"{tb}s"), ok=ca == cb and tb < ta + 2)
    S.check(f"{name} right after 100 answers: all 100 saved", 100, len(runs(b.data, "/item/%")))
    S.check(f"{name}: the app's shutdown code ran", 1, len(S.truth(b, "shutdown")))

def slow_stop(port):
    def f(p, port):
        up(port); time.sleep(1.5)
        stop = threading.Event()
        def page():
            while not stop.is_set(): http(B % (port + 1) + "/api/runs?only=all&route=0&after=0", timeout=2); stop.wait(.05)
        if p.tag.endswith("True"): [threading.Thread(target=page, daemon=True).start() for _ in range(3)]
        with ThreadPoolExecutor(1) as ex:
            g = ex.submit(http, B % port + "/slow/5?secs=2"); time.sleep(.5); c, t = S.stop(p); stop.set(); return p, (c, g.result()), t
    (a, ra, ta), (b, rb, tb) = both("slow", port, f)
    S.check("SIGTERM during a 2 s request, dashboard open: the request ends normally, same exit code", (ra, f"{ta}s"), (rb, f"{tb}s"), ok=ra == rb and tb < ta + 2)
    S.check("that request is saved", [("/slow/5", 200, 0)], [(r["path"], r["status"], r["stopped"]) for r in runs(b.data, "/slow%")])

def bad_start(port):
    import socket
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("127.0.0.1", port)); s.listen()
    r = []
    for h in (False, True):
        p = S.start(uvi(port), f"taken{h}", dash=port + 1, hood=h); r.append(until(lambda: p.poll() is not None, 10) and p.returncode)
    S.check("the app's own port is taken: the process ends with the same code", r[0], r[1]); s.close()
    r = []
    for h in (False, True):
        p = S.start(uvi(port, app="badstart:app"), f"bad{h}", dash=port + 1, hood=h); r.append(until(lambda: p.poll() is not None, 10) and p.returncode)
    S.check("the app's startup code fails: the process ends with the same code", r[0], r[1])

try:
    with ThreadPoolExecutor(3) as ex:
        fs = [ex.submit(die, 20460), ex.submit(killed, 20462), ex.submit(stops, 20464, signal.SIGTERM, "SIGTERM"), ex.submit(stops, 20466, signal.SIGINT, "SIGINT"), ex.submit(slow_stop, 20468), ex.submit(bad_start, 20470)]
        for f in fs: f.result()
finally: S.done()
