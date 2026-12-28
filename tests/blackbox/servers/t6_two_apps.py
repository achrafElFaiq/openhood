"""Two servers at once: different projects, same folder name, the same project twice, two apps in one process, dashboard port taken."""
from common import *
import socket
S = Suite("two apps")
FLOW, DUO = os.path.join(HERE, "apps", "flow"), os.path.join(HERE, "apps", "duo")
u = lambda port, path: f"http://127.0.0.1:{port}{path}"
routes = lambda base: sorted({r["path"] for r in json.loads(http(base + "/api/app")[1])["routes"]})
listed = lambda base: sorted(x["path"] for x in json.loads(http(base + "/api/runs?only=all&route=0")[1])["runs"] if "loop" not in x["path"])
addr = lambda p: (until(lambda: dashboards(S.log(p)), 10) or ["none"])[-1]

def different():
    data = S.path("shared.data")
    a = S.start(uvi(20470), "shop", dash=20471, data=data); up(20470); A = addr(a)
    b = S.start(uvi(20472), "flow", cwd=FLOW, dash=20471, data=data); up(20472); B = addr(b); time.sleep(3)
    S.check("same dashboard port asked twice: first gets it, second gets and prints a free one", "20471 and another", (A, B), ok=A.endswith(":20471") and not B.endswith(":20471") and B != "none")
    S.check("each dashboard shows its own app's routes", (True, False, False, True), ("/order" in routes(A), "/refuse" in routes(A), "/order" in routes(B), "/refuse" in routes(B)))
    many([(u(20470, f"/item/{i}"),) for i in range(40)] + [(u(20472, f"/plain/{i}"),) for i in range(40)])
    until(lambda: len(listed(A)) >= 40 and len(listed(B)) >= 40, 8)
    S.check("runs of two projects, same OPENHOOD_DATA, stay apart", (sorted(f"/item/{i}" for i in range(40)), sorted(f"/plain/{i}" for i in range(40))), (listed(A), listed(B)))
    S.check("one database per project", 2, len(dbs(data)))
    S.stop(a); http(u(20472, "/plain/900")); ok = until(lambda: "/plain/900" in listed(B), 5)
    S.check("the first app stops: the second still answers, saves and shows", True, ok); S.stop(b)

def same_name():
    data, ps = S.path("names.data"), []
    for i, w in enumerate(("teamA", "teamB")):
        d = S.path(w, "backend"); shutil.copytree(SHOP, d, ignore=shutil.ignore_patterns("__pycache__")); ps.append(S.start(uvi(20474 + i), w, cwd=d, dash=20476 + i, data=data))
    up(20474); up(20475); time.sleep(3); http(u(20474, "/item/1")); http(u(20475, "/item/2")); time.sleep(1)
    S.check("two projects whose folders have the same name: runs stay apart", (["/item/1"], ["/item/2"]), (listed(addr(ps[0])), listed(addr(ps[1])))); [S.stop(p) for p in ps]

def twice():
    data = S.path("twice.data"); ps = [S.start(uvi(20478 + i), f"twice{i}", dash=20480 + i, data=data) for i in range(2)]
    up(20478); up(20479); time.sleep(3)
    ans = many([(u(20478 + i % 2, f"/item/{i}"),) for i in range(200)]); r = saved(data, 200, "/item/%")
    S.check("the same project started twice: every call of both saved once", (200, 200, 200), (sum(x[0] == 200 for x in ans), len(r), len({x["path"] for x in r})))
    S.check("the same project started twice: both dashboards show the same newest runs", True, listed(addr(ps[0])) == listed(addr(ps[1])) and len(listed(addr(ps[0]))) > 90); [S.stop(p) for p in ps]

def duo():
    res = []
    for h in (False, True):
        p = S.start(["main.py"], f"duo{h}", cwd=DUO, dash=20486, hood=h, P=20484); up(20484, "/who/0"); up(20485, "/who/0"); time.sleep(3)
        res.append([http(u(20484, "/who/1")), http(u(20485, "/who/2")), http(u(20484, "/in/deep/3"))])
        if h:
            time.sleep(1); r = Counter(x["path"] for x in runs(p.data) if not x["path"].endswith("/0"))
            S.check("two apps in one process: dashboards printed", ["http://127.0.0.1:20486", "http://127.0.0.1:20487"], sorted(dashboards(S.log(p))))
            S.check("two apps in one process: each call saved once", {"/who/1": 1, "/who/2": 1}, {k: v for k, v in r.items() if "deep" not in k})
            S.check("a mounted sub-application's call is saved once", {"/in/deep/3": 1}, {k: v for k, v in r.items() if "deep" in k})
            one = http("http://127.0.0.1:20486/api/runs?only=all&route=0")[1]; two = http("http://127.0.0.1:20487/api/runs?only=all&route=0")[1]
            S.check("two apps in one process: does each dashboard list only its own app's calls", "not documented", ["/who/2" in one, "/who/1" in two], unspecified=True)
            d = [dash_run("http://127.0.0.1:20486", "/who/7"), dash_run("http://127.0.0.1:20487", "/who/8")]; out = {x["path"]: json.loads(x["output"])["app"] for x in saved(p.data, 1, "/who/%") if x["source"] == "dashboard"}
            S.check("two apps in one process: Run in each dashboard reaches its own app", {"/who/7": "one", "/who/8": "two"}, out)
        S.stop(p)
    S.check("two apps in one process: same answers as without openhood", res[0], res[1])

def taken():
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("127.0.0.1", 20489)); s.listen()
    p = S.start(uvi(20488), "taken", dash=20489); up(20488); A = addr(p); until(lambda: http(A + "/api/live")[0] == 200, 10)      # it answers 503 while it reads the code
    S.check("dashboard port held by another program: free port, printed, live", True, (A, http(A + "/api/live")[0]), ok=not A.endswith(":20489") and http(A + "/api/live")[0] == 200); s.close(); S.stop(p)
    for k, v in (("PYTEST_VERSION", "0"),):
        p = S.start(uvi(20488), "off", dash=20489, **{k: v}); up(20488); time.sleep(3); http(u(20488, "/item/1")); time.sleep(.5)
        S.check("under pytest: nothing printed, no dashboard, nothing written", ([], "lost", []), (dashboards(S.log(p)), http("http://127.0.0.1:20489/")[0], dbs(p.data))); S.stop(p)
    ro = S.path("ro"); os.makedirs(ro); os.chmod(ro, 0o500)
    p = S.start(uvi(20488), "readonly", dash=20489, data=ro + "/d"); up(20488); time.sleep(3)
    r = http(u(20488, "/item/1")); x = http("http://127.0.0.1:20489/api/runs?only=all&route=0")
    S.check("data folder not writable: the app answers as usual", (200, '{"n":1,"price":3}'), r)
    S.check("data folder not writable: the dashboard gives the reason ('Runs are not saved: reason')", "a reason", x[1][:200], ok=x[0] == 200 and ("ermission" in x[1] or "not" in x[1])); S.stop(p); os.chmod(ro, 0o700)
    bad = S.path("garbage"); p = S.start(uvi(20488), "g1", dash=20489, data=bad); up(20488); time.sleep(3); http(u(20488, "/item/1")); time.sleep(.5); S.stop(p)
    f = dbs(bad)[0]; open(f, "wb").write(b"not a database" * 500)
    p = S.start(uvi(20488), "g2", dash=20489, data=bad); up(20488); time.sleep(3); r = http(u(20488, "/item/2")); time.sleep(.5); x = http("http://127.0.0.1:20489/api/runs?only=all&route=0")
    S.check("database file damaged before a restart: the app answers as usual", (200, '{"n":2,"price":6}'), r)
    S.check("database file damaged before a restart: what the dashboard says", "saves in a new file, or gives the reason", x[1][:250], unspecified=True); S.stop(p)
try:
    with ThreadPoolExecutor(3) as ex:
        for f in [ex.submit(g) for g in (different, same_name, twice, duo, taken)]: f.result()
finally: S.done()
