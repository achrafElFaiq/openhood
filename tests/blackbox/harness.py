import os, subprocess, sys, time, json, socket, signal
import httpx
PY = "/Users/achrafelfaiq/Desktop/Projects/langgraph-security-scanner/langgraph-ai-compliance-assistant/.venv/bin/python"
BB = os.path.dirname(os.path.abspath(__file__))

def port_open(p):
    s = socket.socket(); s.settimeout(0.2)
    try:
        s.connect(("127.0.0.1", p)); return True
    except OSError: return False
    finally: s.close()

class App:
    def __init__(self, appdir, module, app_port, dash_port=None, data=None, env=None, workers=None):
        self.appdir, self.module, self.app_port, self.dash_port = appdir, module, app_port, dash_port
        self.data = data or os.path.join(BB, "data", f"{module}_{app_port}")
        os.makedirs(self.data, exist_ok=True)
        self.env = dict(os.environ); self.env["OPENHOOD_DATA"] = self.data; self.env["PYTHONPATH"] = os.path.join(BB, "apps")
        self.env.pop("PYTEST_CURRENT_TEST", None)
        if dash_port: self.env["DASH_PORT"] = str(dash_port)
        self.env.update(env or {})
        self.proc = None
    def start(self, wait_dash=True, timeout=30):
        log = open(os.path.join(BB, "logs", f"{self.module}_{self.app_port}.log"), "a")
        os.makedirs(os.path.join(BB, "logs"), exist_ok=True)
        self.proc = subprocess.Popen([PY, "-m", "uvicorn", f"{self.module}:app", "--port", str(self.app_port), "--log-level", "warning"],
                                     cwd=self.appdir, env=self.env, stdout=log, stderr=subprocess.STDOUT)
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.proc.poll() is not None: raise RuntimeError("app died: " + open(os.path.join(BB, "logs", f"{self.module}_{self.app_port}.log")).read()[-300:])
            if port_open(self.app_port) and (not wait_dash or not self.dash_port or port_open(self.dash_port)): break
            time.sleep(0.2)
        else:
            self.stop(); raise RuntimeError("timeout starting")
        time.sleep(0.5)
        return self
    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGINT)
            try: self.proc.wait(10)
            except subprocess.TimeoutExpired: self.proc.kill(); self.proc.wait()
    def url(self, path): return f"http://127.0.0.1:{self.app_port}{path}"
    def dash(self, path, **params):
        r = httpx.get(f"http://127.0.0.1:{self.dash_port}{path}", params=params, timeout=30)
        try: return r.json()
        except Exception: return {"_status": r.status_code, "_text": r.text[:500]}
    def __enter__(self): return self.start()
    def __exit__(self, *a): self.stop()

RESULTS = []
def check(aspect, expected, actual, ok):
    RESULTS.append(dict(aspect=aspect, expected=str(expected), actual=str(actual)[:300], ok=bool(ok)))
    print(("PASS " if ok else "FAIL ") + aspect + " | exp=" + str(expected)[:120] + " | act=" + str(actual)[:200], flush=True)

def save(name):
    os.makedirs(os.path.join(BB, "results"), exist_ok=True)
    json.dump(RESULTS, open(os.path.join(BB, "results", name + ".json"), "w"), indent=1)

def start_fakes():
    if port_open(9150): return None
    p = subprocess.Popen([PY, os.path.join(BB, "fakes.py")], stdout=subprocess.PIPE)
    p.stdout.readline(); return p

def marker_lines(path):
    d = {}
    for i, l in enumerate(open(path), 1):
        if "# L:" in l: d[l.split("# L:")[1].strip()] = i
    return d

def decode_seen(call):
    """returns {line: [ {var: text}, ... ]}"""
    det = call.get("detail") or {}
    texts = det.get("texts") or []
    out = {}
    for ln, passes in (det.get("seen") or {}).items():
        out[int(ln)] = [{k: (texts[v] if isinstance(v, int) and v < len(texts) else v) for k, v in p.items()} for p in passes]
    return out

def wait_ready(a, timeout=180):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            r = httpx.get(f"http://127.0.0.1:{a.dash_port}/api/runs", timeout=10)
            if r.status_code == 200: return time.time() - t0
        except Exception: pass
        time.sleep(0.5)
    raise RuntimeError("dashboard never ready")
def _ready(self, timeout=180, path="/api/runs"):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if httpx.get(f"http://127.0.0.1:{self.dash_port}{path}", timeout=10).status_code == 200: return self
        except Exception: pass
        time.sleep(0.5)
    self.stop(); raise RuntimeError("dashboard never ready")
App.ready = _ready
