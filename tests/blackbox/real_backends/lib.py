import atexit, json, os, signal, socket, subprocess, sys, time, urllib.request, urllib.error, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); REPOS = os.environ["REPOS"]
PG = os.environ.get("PGBIN", "/opt/homebrew/Cellar/postgresql@17/17.9/bin"); SHARED = os.path.join(HERE, "..", "venv", "bin", "python")
PY = {"compliance": REPOS + "/langgraph-ai-compliance-assistant/.venv/bin/python", "gptr": REPOS + "/gpt-researcher/.venv/bin/python"}
procs, RESULTS = [], []
SB = '(version 1)(allow default)(deny network-outbound (remote ip "*:*"))(allow network-outbound (remote ip "localhost:*"))'
def stop(p, sig=signal.SIGTERM):
    if p.poll() is None:
        p.send_signal(sig)
        try: p.wait(8)
        except subprocess.TimeoutExpired: p.kill(); p.wait()
@atexit.register
def bye():
    for p in reversed(procs): stop(p)
signal.signal(signal.SIGTERM, lambda *a: sys.exit(1))
def free_ports():                          # wait while other tests hold most of the machine's local ports
    for _ in range(60):
        try:
            with socket.create_server(("127.0.0.1", 0)) as s, socket.create_connection(s.getsockname()): return
        except OSError: time.sleep(1)
def must_be_free(*ports):                  # an old server on one of our ports would answer in place of the new one
    for port in ports:
        with socket.socket() as s:
            if port and s.connect_ex(("127.0.0.1", port)) == 0: raise SystemExit(f"port {port} is already used")
def wait_port(port, p, secs=60):
    for _ in range(secs * 10):
        if p and p.poll() is not None: raise SystemExit(f"process died, see its log (port {port})")
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0: return
        time.sleep(0.1)
    raise SystemExit(f"port {port} never opened")
def work(name, fresh=True):
    d = os.path.join(HERE, "work", name)
    if fresh: shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True); return d
BASE = {"PATH": "/usr/bin:/bin", "HOME": os.path.join(HERE, "home"), "LANG": "en_US.UTF-8", "PYTHONDONTWRITEBYTECODE": "1", "TMPDIR": os.path.join(HERE, "tmp")}
for k in ("HOME", "TMPDIR"): os.makedirs(BASE[k], exist_ok=True)
free_ports()
def stub(port, d, delay=0.03):
    must_be_free(port); log = os.path.join(d, "stub.jsonl"); open(log, "w").close()
    p = subprocess.Popen([SHARED, "-B", os.path.join(HERE, "stub.py"), str(port), log, str(delay)], env=BASE, stdout=open(os.path.join(d, "stub.out"), "w"), stderr=subprocess.STDOUT); procs.append(p); wait_port(port, p); return log
def postgres(port, d):
    subprocess.run([PG + "/initdb", "-D", os.path.join(d, "pgdata"), "-U", "tester", "-A", "trust", "-E", "UTF8", "--locale=C"], check=True, env={**BASE, "LC_ALL": "C"}, stdout=subprocess.DEVNULL)
    return pg_start(port, d)
def pg_start(port, d):
    p = subprocess.Popen([PG + "/postgres", "-D", os.path.join(d, "pgdata"), "-p", str(port), "-c", "listen_addresses=127.0.0.1", "-c", "unix_socket_directories=", "-c", "log_statement=all"], env={**BASE, "LC_ALL": "C"}, stdout=open(os.path.join(d, "pg.log"), "a"), stderr=subprocess.STDOUT); procs.append(p); wait_port(port, p); time.sleep(.5); return p
def app(name, mode, port, d, env, oh=None, tag=None):
    tag = tag or mode; must_be_free(port, oh)
    e = {**BASE, **env, "PYTHONPATH": os.path.join(HERE, "ohpath"), "OH_PORT": str(oh or 0), "OPENHOOD_DATA": os.path.join(d, "oh_data"), "TRUTH": os.path.join(d, "truth.jsonl")}
    if mode != "openhood": e["PYTEST_VERSION"] = "0"
    p = subprocess.Popen(["/usr/bin/sandbox-exec", "-p", SB, PY[name], "-B", os.path.join(HERE, "launch.py"), name, mode, str(port)], env=e, stdout=open(os.path.join(d, tag + ".log"), "w"), stderr=subprocess.STDOUT)
    procs.append(p); wait_port(port, p, 90); return p
def http(port, method, path, body=None, headers=None, timeout=60, raw=False):
    data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
    h = {"content-type": "application/json", **(headers or {})} if data is not None else dict(headers or {})
    r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, method=method, headers=h)
    for left in range(60, -1, -1):
        try:
            with urllib.request.urlopen(r, timeout=timeout) as x: code, text, hd = x.status, x.read(), dict(x.headers)
        except urllib.error.HTTPError as x: code, text, hd = x.code, x.read(), dict(x.headers)
        except urllib.error.URLError as x:          # the machine is out of local ports (other tests running): nothing was sent, try again
            if getattr(x.reason, "errno", 0) == 49 and left: time.sleep(1); continue
            raise
        break
    if raw: return code, text, hd
    try: return code, json.loads(text)
    except ValueError: return code, text.decode("utf8", "replace")
def runs(oh, want=None, secs=15):          # every saved run, oldest first; waits for `want` of them
    for _ in range(secs * 5):
        x = http(oh, "GET", "/api/runs?only=all&route=0")[1]
        if want is None or len(x["runs"]) >= want: break
        time.sleep(.2)
    return list(reversed(x["runs"])), x
saved = lambda oh, i: http(oh, "GET", f"/api/saved?id={i}")[1]
def plain(x): return {" > ".join(map(str, k)) if isinstance(k, tuple) else k: plain(v) for k, v in x.items()} if isinstance(x, dict) else [plain(v) for v in x] if isinstance(x, (list, tuple)) else x
def check(name, expected, actual, ok=None, unspecified=False):
    ok = (expected == actual) if ok is None else ok
    s = "unspecified" if unspecified else "pass" if ok else "fail"
    RESULTS.append({"check": name, "expected": plain(expected), "actual": plain(actual), "status": s}); print(f"{s:11} {name}" + ("" if s == "pass" else f"\n     expected {str(expected)[:700]}\n     actual   {str(actual)[:700]}"), flush=True)
def finish(name):
    json.dump(RESULTS, open(os.path.join(HERE, f"results_{name}.json"), "w"), indent=1, ensure_ascii=False, default=str)
    c = {s: sum(r["status"] == s for r in RESULTS) for s in ("pass", "fail", "unspecified")}; print(name, c); return c
def read(log): return [json.loads(x) for x in open(log) if x.strip()]
def ready(oh, secs=150):                   # until the dashboard has read the code; returns the seconds it took
    t = time.time()
    while time.time() - t < secs:
        if http(oh, "GET", "/api/live", raw=True)[0] == 200: return round(time.time() - t, 1)
        time.sleep(.25)
    raise SystemExit(f"the dashboard was still reading the code after {secs} s")
