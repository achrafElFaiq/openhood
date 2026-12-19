"""Shared tools for the ops tests. Nothing here knows how openhood works inside: it starts apps, calls them, reads the saved SQLite file."""
import glob, http.server as hs, json, os, re, shutil, signal, sqlite3, subprocess, sys, threading, time, urllib.error, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import psutil

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.environ.get("TEST_PY", os.path.join(HERE, "..", "venv", "bin", "python"))
SHOP = os.path.join(HERE, "apps", "shop")

OPEN = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
class Suite:
    def __init__(self, name):
        self.name, self.out, self.procs = name, [], []
        self.work = os.path.join(HERE, "work", name)
        shutil.rmtree(self.work, ignore_errors=True)
        os.makedirs(self.work)
        os.makedirs(os.path.join(HERE, "out"), exist_ok=True)

    def check(self, what, expected, actual, ok=None, unspecified=False):
        ok = (expected == actual) if ok is None else bool(ok)
        status = "unspecified" if unspecified else "pass" if ok else "fail"
        self.out.append({"check": f"{self.name}: {what}", "expected": str(expected)[:600], "actual": str(actual)[:600], "status": status})
        print(f"{status.upper():11} {what}" + ("" if status == "pass" else f"\n     expected {str(expected)[:400]}\n     actual   {str(actual)[:400]}"), flush=True)

    def path(self, *p):
        return os.path.join(self.work, *p)

    def start(self, args, tag, cwd=SHOP, dash=None, hood=True, data=None, **env):
        """Start one server. Its ground truth goes to work/<tag>.truth, its output to work/<tag>.log"""
        e = {k: v for k, v in os.environ.items() if not k.startswith("OPENHOOD")}
        e.update(PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1", TRUTH=self.path(tag + ".truth"), USE_OPENHOOD="1" if hood else "0",
                 OPENHOOD_DATA=data or self.path(tag + ".data"), UPSTREAM="http://127.0.0.1:1")
        if dash: e["DASH"] = str(dash)
        e.update({k: str(v) for k, v in env.items()})
        open(e["TRUTH"], "a").close()
        log = open(self.path(tag + ".log"), "a")
        p = subprocess.Popen([PY, *args], cwd=cwd, env=e, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        p.tag, p.data, p.kids = tag, e["OPENHOOD_DATA"], set()
        self.procs.append(p)
        return p

    def log(self, p): return open(self.path(p.tag + ".log")).read()
    def truth(self, p, *kinds):
        rows = [l.split() for l in open(self.path(p.tag + ".truth"))]
        return [(k, int(n), int(pid)) for k, n, pid in rows if not kinds or k in kinds]

    def stop(self, p, sig=signal.SIGTERM, wait=15):
        """Returns (exit code, seconds). Only ever touches this process and its children."""
        family(p)
        t = time.time()
        if p.poll() is None: p.send_signal(sig)
        try: code = p.wait(wait)
        except subprocess.TimeoutExpired: code = "still running"
        took = time.time() - t
        for k in p.kids | {p.pid}: kill(k)
        if code == "still running": p.wait()
        return code, round(took, 2)

    def done(self):
        for p in self.procs:
            if p.poll() is None: self.stop(p, signal.SIGKILL, 5)
            for k in p.kids: kill(k)
        json.dump(self.out, open(os.path.join(HERE, "out", self.name + ".json"), "w"), indent=1)
        n = Counter(x["status"] for x in self.out)
        print(f"== {self.name}: {dict(n)}")

def kill(x):
    """x: a psutil.Process kept from family(), or a pid of our own Popen. psutil checks the start time, so a reused pid is never hit."""
    try: (x if isinstance(x, psutil.Process) else psutil.Process(x)).kill()
    except psutil.Error: pass

def family(p):
    try: p.kids |= set(psutil.Process(p.pid).children(recursive=True))
    except psutil.Error: pass
    return [k for k in p.kids if k.is_running() and k.status() != psutil.STATUS_ZOMBIE]

def until(f, secs=15, step=0.05):
    end = time.time() + secs
    while time.time() < end:
        try:
            x = f()
            if x: return x
        except Exception: pass
        time.sleep(step)
    return None

def http(url, data=None, timeout=15, method=None):
    """(status, body), or ('lost', kind) when the connection broke"""
    h = {"content-type": "application/json"} if data is not None else {}
    r = urllib.request.Request(url, json.dumps(data).encode() if data is not None else None, h, method=method)
    for wait in range(200):
        try:
            with OPEN(r, timeout=timeout) as x: return x.status, x.read().decode()
        except urllib.error.HTTPError as e: return e.code, e.read().decode()
        except Exception as e:
            # 49: this machine has no free client port left for a moment (other tests run beside this one). Nothing was sent: try again
            if getattr(getattr(e, "reason", e), "errno", 0) == 49: time.sleep(0.1); continue
            return "lost", f"{type(e).__name__} {getattr(e, 'reason', e)}"
    return "lost", "no client port"

def up(port, path="/loop", secs=20):
    return until(lambda: http(f"http://127.0.0.1:{port}{path}", timeout=2)[0] == 200, secs)

def many(jobs, workers=16):
    with ThreadPoolExecutor(workers) as ex: return list(ex.map(lambda j: http(*j) if isinstance(j, tuple) else http(j), jobs))

def dbs(data): return sorted(glob.glob(os.path.join(data, "**", "*.db"), recursive=True))

def q(db, sql, *a):
    c = sqlite3.connect(db, timeout=10); c.row_factory = sqlite3.Row
    try: return [dict(r) for r in c.execute(sql, a)]
    finally: c.close()

def runs(data, like="%"):
    """Saved runs of every database under data, oldest first"""
    return [r for d in dbs(data) for r in q(d, "select r.id, r.source, r.path, r.status, r.stopped, r.traced, r.dropped, r.duration_us, r.output_size, r.output_label, t.path route,"
            " i.body input, o.body output from run r join route t on t.id=r.route_id left join payload i on i.id=r.input_id left join payload o on o.id=r.output_id"
            " where r.path like ? order by r.id", like)]

def calls(data, run_id):
    return [r["qualname"] for r in q(dbs(data)[0], "select f.qualname from call c join function_version v on v.id=c.version_id join function f on f.id=v.function_id where run_id=? order by step", run_id)]

def saved(data, n, like="%", secs=10):
    """The saved runs, once there are at least n or the time is over"""
    until(lambda: len(runs(data, like)) >= n, secs)
    time.sleep(0.3)      # room for a run saved twice to show up
    try: return runs(data, like)
    except Exception as e: return []

def dashboards(text): return re.findall(r"\[openhood\] (http://[\w.:]*[0-9])", text)

def dash_run(base, path, method="GET", secs=15):
    """Press Run, as the page does"""
    s, b = http(base + "/api/run", {"route": "x", "method": method, "path": path, "query": "", "headers": [], "body": ""})
    if s != 200: return s, b
    i, ev, end = json.loads(b)["id"], [], time.time() + secs
    while time.time() < end:
        x = json.loads(http(f"{base}/api/run?id={i}&since={len(ev)}")[1]); ev += x["events"]
        if x["done"]: return 200, ev
        time.sleep(0.05)
    return "not finished", ev

class Upstream:
    """A local server our app calls. It counts what it really received."""
    def __init__(self, port):
        seen = self.seen = []
        class H(hs.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path); b = f"up{self.path}".encode()
                self.send_response(200); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
            def log_message(self, *a): pass
        self.s = hs.ThreadingHTTPServer(("127.0.0.1", port), H)
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
    def close(self): self.s.shutdown(); self.s.server_close()

def uvi(port, *more, app="main:app"): return ["-m", "uvicorn", app, "--host", "127.0.0.1", "--port", str(port), *more]
