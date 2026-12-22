"""Starts the fake LLMs and the app (with / without openhood), all confined to this machine by a macOS sandbox."""
import atexit, json, os, pathlib, shutil, socket, sqlite3, subprocess, sys, time, asyncio
import httpx
HERE = pathlib.Path(__file__).resolve().parent
PY = os.environ.get("PY", str(HERE.parent / "venv/bin/python"))
BOX = '(version 1)(allow default)(deny network-outbound (remote ip "*:*"))(allow network-outbound (remote ip "localhost:*"))'
R = []

def check(name, expected, actual, status=None):
    s = status or ("pass" if expected == actual else "fail")
    R.append({"check": name, "expected": expected, "actual": actual, "status": s})
    print(f"{s:12} {name}" + ("" if s == "pass" else f"\n      expected {str(expected)[:300]}\n      actual   {str(actual)[:300]}"), flush=True)

def wait(port, p=None):
    for _ in range(300):
        if p and p.poll() is not None: raise SystemExit(f"process died, port {port}")
        try: socket.create_connection(("127.0.0.1", port), .2).close(); return
        except OSError: time.sleep(.1)
    raise SystemExit(f"nothing on {port}")

class Env:
    def __init__(self, name, base, plain=True, proj="proj", args=()):
        self.name, self.procs = name, []
        self.w = HERE / "work" / name; shutil.rmtree(self.w, ignore_errors=True); self.w.mkdir(parents=True)
        self.oa, self.an, self.app, self.dash, self.plain = base, base + 1, base + 2, base + 3, base + 4
        self.log = self.w / "llm.jsonl"; self.log.touch()
        for p in (self.oa, self.an): self.start([PY, str(HERE / "fake_llm.py"), str(p)], p, {"LLM_LOG": str(self.log)}, f"llm{p}")
        uv = [PY, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--log-level", "warning", *args, "--port"]
        self.on = self.start(uv + [str(self.app)], self.app, {"USE_OPENHOOD": "1", "DASH_PORT": str(self.dash)}, "on", proj)
        if plain: self.off = self.start(uv + [str(self.plain)], self.plain, {"USE_OPENHOOD": "0"}, "off", proj)
    def start(self, cmd, port, env, tag, proj=None):
        try: socket.create_connection(("127.0.0.1", port), .2).close(); raise SystemExit(f"port {port} busy")
        except OSError: pass
        e = {k: v for k, v in os.environ.items() if not k.startswith(("LANG", "OPENAI", "ANTHROPIC", "OTEL", "OPENHOOD", "PYTEST")) and "PROXY" not in k.upper()}
        e |= {"LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false", "OTEL_SDK_DISABLED": "true", "OPENHOOD_DATA": str(self.w / "data"), "PYTHONDONTWRITEBYTECODE": "1",
              "FAKE_OPENAI": f"http://127.0.0.1:{self.oa}/v1", "FAKE_ANTHROPIC": f"http://127.0.0.1:{self.an}"} | env
        p = subprocess.Popen(["/usr/bin/sandbox-exec", "-p", BOX, *cmd], env=e, cwd=str(HERE / (proj or ".")), stdout=open(self.w / f"{tag}.out", "w"), stderr=subprocess.STDOUT)
        self.procs.append(p); atexit.register(lambda: p.poll() is None and p.terminate()); wait(port, p); return p
    def __enter__(self): return self
    def __exit__(self, *a):
        for p in self.procs: p.terminate()
        for p in self.procs:
            try: p.wait(8)
            except subprocess.TimeoutExpired: p.kill()
    def truth(self): return [json.loads(l) for l in self.log.read_text().splitlines()]
    def db(self):
        f = [p for p in (self.w / "data").rglob("*") if p.is_file() and p.read_bytes()[:15] == b"SQLite format 3"]
        c = sqlite3.connect(f"file:{f[0]}?mode=ro", uri=True); c.row_factory = sqlite3.Row; return c

def save(name): 
    (HERE / "work").mkdir(exist_ok=True); (HERE / "work" / f"{name}.results.json").write_text(json.dumps(R, indent=1, default=str))
    n = {s: sum(r["status"] == s for r in R) for s in ("pass", "fail", "unspecified")}; print(name, n)

def ready(e):
    c = httpx.Client(timeout=30, trust_env=False); t = time.time()
    while time.time() - t < 60:
        try:
            if c.get(f"http://127.0.0.1:{e.dash}/api/app").status_code == 200: return c
        except httpx.HTTPError: pass
        time.sleep(.3)
    raise SystemExit("dashboard never ready")

def settle(e, n, t=20):
    """waits until n runs are saved"""
    end = time.time() + t
    while time.time() < end:
        try:
            if e.db().execute("select count(*) from run").fetchone()[0] >= n: break
        except (IndexError, sqlite3.Error): pass
        time.sleep(.3)
    time.sleep(.5)

def load(e):
    """every saved run with its calls, errors and external calls, read from the SQLite file"""
    d = e.db(); out = []
    body = dict(d.execute("select id, body from payload").fetchall())
    for r in d.execute("select r.*, o.path tpl from run r join route o on o.id = r.route_id order by r.id").fetchall():
        x = dict(r); x["input"], x["output"] = body.get(x["input_id"]), body.get(x["output_id"])
        x["calls"] = [dict(c) | {"in": body.get(c["input_id"]), "out": body.get(c["output_id"]), "detail": json.loads(body.get(c["detail_id"]) or "{}")}
                      for c in d.execute("select c.*, f.qualname name from call c join function_version v on v.id=c.version_id join function f on f.id=v.function_id where run_id=? order by step", (x["id"],))]
        x["ext"] = [dict(q) for q in d.execute("select * from external_call where run_id=?", (x["id"],))]
        x["errors"] = [dict(q) for q in d.execute("select * from error where run_id=?", (x["id"],))]
        out.append(x)
    return out
def names(run):
    from collections import Counter
    return dict(sorted(Counter(c["name"] for c in run["calls"]).items()))
def leaked(e):
    """files of the data folder where the fake keys can be read"""
    return sorted({p.name for p in (e.w / "data").rglob("*") if p.is_file() for k in (b"sk-proj-FAKE", b"sk-ant-api03-FAKE") if k in p.read_bytes()})
