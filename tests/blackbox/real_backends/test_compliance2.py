"""The compliance assistant under less tidy conditions: before the dashboard is ready, from the dashboard, 8 requests at once, a client that leaves, a dead database, a restart."""
from scen_compliance import *; from truth import *
from concurrent.futures import ThreadPoolExecutor
import base64
from http.client import HTTPConnection
d = work("compliance2"); log = stub(20314, d, 0.1); db = database(20315, d); E = env(20314, 20315)
Qs = [(f"c{i}", "POST", "/chat", {"input_text": q + f" numero{i}", "thread_id": f"c{i}"}) for i, q in enumerate([Q, Q + " fabule", Q + " hors sujet", "Bonjour", Q, "DORA incidents TIC", "Bonjour", Q + " fabule"])]
def together(port):
    with ThreadPoolExecutor(8) as ex: return dict(ex.map(lambda x: (x[0], http(port, x[1], x[2], x[3], {"x-rid": x[0]})), Qs))
def leave(port, rid):            # reads the first event of the stream, then closes
    c = HTTPConnection("127.0.0.1", port, timeout=20); c.request("POST", "/chat/stream", json.dumps({"input_text": Q, "thread_id": rid}), {"content-type": "application/json", "x-rid": rid}); r = c.getresponse(); x = r.fp.readline(); c.sock.close() if c.sock else None; r.close(); return x
p = app("compliance", "truth", 20311, d, E); A = together(20311)
stop(db); down = http(20311, "GET", "/health/ready", headers={"x-rid": "dbdown"}); stats = http(20311, "GET", "/ingestion/stats", headers={"x-rid": "statsdown"}); stop(p); T = Truth(d + "/truth.jsonl"); db = pg_start(20315, d)
p = app("compliance", "openhood", 20312, d, E, oh=20313)
early = http(20312, "GET", "/ingestion/stats"); t = ready(20313); R, _ = runs(20313, 1)
check("a request made while the code is still being read is answered and saved", (200, 200, "/ingestion/stats"), (early[0], R[0]["status"], R[0]["path"])); check("  its functions (the documentation says nothing of this moment)", 2, R[0]["calls"], unspecified=True)
B = together(20312); R, _ = runs(20313, 9); mine = {json.loads(r["input"])["body"]["thread_id"]: r for r in R[1:]}
check("8 at once: same answers", A, B); check("8 at once: 8 runs", sorted(A), sorted(mine)); hit = 0; want = len(read(log)) // 2
for rid, *_ in Qs:
    s = saved(20313, mine[rid]["id"]); compare(check, f"at once {rid}", T, rid, s); hit += sum(e["times"] for e in s["external"] if e["port"] == 20314)
    other = [c["qualname"] for c in s["calls"] for v in c["input"] if "numero" in str(v["value"]) and f"numero{rid[1:]}" not in str(v["value"])]; check(f"at once {rid}: no value of another request", [], other)
check("8 at once: requests to the LLM (the documentation warns that some can be missed)", want, hit, unspecified=True)
# from the dashboard
def dash(method, path, body):
    rt = next(r for r in http(20313, "GET", "/api/routes")[1]["routes"] if r["full_path"] == path and r["method"] == method); h = [["content-type", "application/json"]] if body else []
    i = http(20313, "POST", "/api/run", {"route": rt.get("id") or f"{method} {path}", "method": method, "path": path, "query": "", "headers": h, "body": base64.b64encode(json.dumps(body).encode() if body else b"").decode()})[1]["id"]; ev = []
    for _ in range(300):
        x = http(20313, "GET", f"/api/run?id={i}&since={len(ev)}")[1]; ev += x["events"]
        if x["done"]: return ev
        time.sleep(.1)
n = len(runs(20313)[0]); ev = dash("POST", "/chat", {"input_text": Q, "thread_id": "dash"}); json.dump(ev, open(d + "/events.json", "w"), indent=1, ensure_ascii=False)
R, _ = runs(20313, n + 1); r = R[-1]; s = saved(20313, r["id"]); check("from the dashboard: saved, with its origin", ("dashboard", "/chat", 200), (r["source"], r["path"], r["status"]))
ref = saved(20313, mine["c0"]["id"]); check("from the dashboard: the same functions as the same question over HTTP", {}, diff(o_names(ref), o_names(s))); check("from the dashboard: live graph and saved run have the same calls", sum(o_names(s).values()), sum(e.get("t") == "start" for e in ev))
check("from the dashboard, alone: every LLM request is seen", 12, sum(e["times"] for e in s["external"] if e["port"] == 20314))
# a client that leaves
leave(20312, "gone"); R, _ = runs(20313, n + 2); r = R[-1]; check("a client that leaves a stream: the run is saved as stopped", ("/chat/stream", 1), (r["path"], r["stopped"]), unspecified=True)
check("  the app still answers", 200, http(20312, "GET", "/health")[0])
# secrets in a body
http(20312, "POST", "/chat", {"input_text": "Bonjour, ma clé est sk-proj-madeupAAAABBBBCCCCDDDDEEEEFFFFGGGGHHHH1234", "thread_id": "s1", "password": "madeup-hunter2"}, {"authorization": "Bearer madeup-bearer-77"}); R, X = runs(20313, n + 4)
raw = b"".join(open(X["file"] + e, "rb").read() for e in ("", "-wal") if os.path.exists(X["file"] + e)); check("keys and passwords of a request are not saved", [], [k.decode() for k in (b"sk-proj-madeup", b"madeup-hunter2", b"madeup-bearer-77") if k in raw]); print("    saved input:", R[-1]["input"])
# the database is gone
stop(db); o = http(20312, "GET", "/health/ready"); check("database gone: same answer", down, o); R, _ = runs(20313, n + 5); s = saved(20313, R[-1]["id"])
truth_h = sorted({x for c in T.of("dbdown") for x in T.handled[c["id"]] if c["name"] == "ready"}); check("database gone, /health/ready: the error is shown as handled by ready()", (503, truth_h, ["ready"]), (R[-1]["status"], sorted({e["exception"].split(".")[-1] for e in s["errors"]}), [next(c["qualname"] for c in s["calls"] if c["step"] == e["caught_step"]) for e in s["errors"] if e["caught_step"] is not None])); compare(check, "database gone, ready", T, "dbdown", s)
o = http(20312, "GET", "/ingestion/stats"); check("database gone: /ingestion/stats same answer", stats, o); R, _ = runs(20313, n + 6); s = saved(20313, R[-1]["id"]); compare(check, "database gone, stats", T, "statsdown", s); check("database gone, stats: not handled", [(1, None)], [(e["escaped"], e["caught_step"]) for e in s["errors"]])
for f, w in (("errors", lambda r: (r["status"] or 0) >= 400 or r["errors"]), ("external", lambda r: r["external"]), ("new", lambda r: r["new"])): R, _ = runs(20313); check(f"Runs filter {f}", [r["id"] for r in R if w(r)], list(reversed([r["id"] for r in http(20313, "GET", f"/api/runs?only={f}&route=0")[1]["runs"]])))
# restart
before = [(r["id"], r["path"], r["status"]) for r in runs(20313)[0]]; stop(p); time.sleep(1); db = pg_start(20315, d); p = app("compliance", "openhood", 20312, d, E, oh=20313, tag="again"); ready(20313); http(20312, "GET", "/health")
R, _ = runs(20313, len(before) + 1); check("after a restart the runs are still there, and new ones follow", before, [(r["id"], r["path"], r["status"]) for r in R[:-1]])
check("nothing was written in the project", "", subprocess.run(["find", "apps/compliance", "-newer", d + "/stub.out", "-type", "f"], cwd=HERE, capture_output=True, text=True).stdout)
finish("compliance2")
