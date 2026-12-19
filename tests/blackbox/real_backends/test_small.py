"""The smallest apps for what the real ones showed. Each is started and called 3 times."""
from lib import *
out = {}
for n in (1, 2, 3):
    d = work(f"small{n}"); p = subprocess.Popen([SHARED, "-B", HERE + "/small/small_srv.py", "20344"], env=BASE); procs.append(p); wait_port(20344, p)
    e = {**BASE, "SRV": "http://127.0.0.1:20344", "OH_PORT": "20343", "OPENHOOD_DATA": d + "/oh_data"}
    must_be_free(20342, 20343); a = subprocess.Popen([SHARED, "-B", "-m", "uvicorn", "small_app:app", "--port", "20342", "--log-level", "warning", "--loop", "asyncio"], cwd=HERE + "/small", env=e, stdout=open(d + "/app.log", "w"), stderr=subprocess.STDOUT); procs.append(a); wait_port(20342, a); ready(20343)
    paths = ["/fields", "/one", "/one-sync", "/two", "/two-sync", "/thread", "/thread-http", "/openai"]
    for x in paths: http(20342, "GET", x)
    R, X = runs(20343, 8); s = {x: saved(20343, r["id"]) for x, r in zip(paths, R)}
    show = next(c for c in s["/fields"]["calls"] if c["qualname"] == "show")
    check(f"run {n}: a dataclass argument is shown with its 5 fields", ["text", "tags", "opt", "n", "d"], [k for k in ("text", "tags", "opt", "n", "d") if k + "=" in show["input"][0]["value"]]); check(f"run {n}: a returned model is shown with its 3 fields", ["answer", "items", "note"], [k for k in ("answer", "items", "note") if k + "=" in show["output"]])
    print("        ", repr(show["input"][0]["value"]), repr(show["output"]))
    for x, what in (("/one", "GET /json HTTP/1.1"), ("/one-sync", "GET /json HTTP/1.1"), ("/two", "GET /redirect HTTP/1.1"), ("/two-sync", "GET /redirect HTTP/1.1")):
        w = next(c for c in s[x]["calls"] if c["qualname"].startswith("call"))["detail"]["wire"]; print("        ", x, json.dumps(w)[:900], s[x]["external"])
        check(f"run {n}: {x}: what was sent starts with its request line", what, w[0]["out"][:len(what)])
        check(f"run {n}: {x}: the gzip reply is shown decoded", True, '"hello": "world"' in w[-1]["back"] or '"hello":"world"' in w[-1]["back"])
        if "two" in x: check(f"run {n}: {x}: one line that sent 2 requests counts", 2, sum(q["times"] for q in s[x]["external"]), unspecified=True)
    check(f"run {n}: /thread: a function run in a thread reaches nothing outside", [], s["/thread"]["external"])
    for x, what in (("/thread-http", "GET /json HTTP/1.1"), ("/openai", "GET /v1/models HTTP/1.1")):
        w = [w for c in s[x]["calls"] for w in (c["detail"] or {}).get("wire", [])]; print("        ", x, json.dumps(w)[:1200], s[x]["external"])
        check(f"run {n}: {x}: one address, one request", [(20344, 1)], [(e["port"], e["times"]) for e in s[x]["external"]])
        check(f"run {n}: {x}: what was sent is the request and nothing else", (what, False), (w[0]["out"][:len(what)], "\0" in w[0]["out"]))
    stop(a); stop(p)
finish("small")
