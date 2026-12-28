import contextlib, json, os, pathlib, re, shutil, socket, sqlite3, subprocess, sys, time, httpx
HERE = pathlib.Path(__file__).resolve().parent
PY = os.environ.get("OH_PY", str(HERE.parent / "venv/bin/python"))
PGBIN = os.environ.get("PGBIN", "/opt/homebrew/Cellar/postgresql@17/17.9/bin")
def wait_port(p, t=20):
    end = time.time() + t
    while time.time() < end:
        with contextlib.suppress(OSError), socket.create_connection(("127.0.0.1", p), .3): return
        time.sleep(.05)
    raise RuntimeError(f"port {p} never opened")
def stop(p):
    if p.poll() is None:
        p.terminate()
        try: p.wait(10)
        except subprocess.TimeoutExpired: p.kill(); p.wait()
class Env:
    """Own postgres + own redis-like server + the app. base = first of 8 ports."""
    def __init__(s, name, base):
        s.name, s.base, s.pg, s.rd, s.app, s.oh = name, base, base, base + 1, base + 2, base + 3
        s.dir = HERE / "work" / name; shutil.rmtree(s.dir, ignore_errors=True); s.dir.mkdir(parents=True); s.procs = []
    def __enter__(s):
        try:
            env = {**os.environ, "LC_ALL": "C", "LANG": "C"}
            subprocess.run([PGBIN + "/initdb", "-D", s.dir / "db", "-U", "shop", "-A", "trust", "-E", "UTF8", "--no-sync"], check=True, capture_output=True, env=env)
            s.pglog = s.dir / "pg.log"
            opts = {"listen_addresses": "127.0.0.1", "port": s.pg, "unix_socket_directories": "", "log_statement": "all", "log_connections": "on", "fsync": "off",
                    "log_line_prefix": "%m|%p|%a|", "max_connections": 150, "shared_buffers": "16MB", "max_wal_size": "64MB", "min_wal_size": "32MB", "wal_level": "minimal", "max_wal_senders": 0}
            s.spawn([PGBIN + "/postgres", "-D", s.dir / "db"] + [x for k, v in opts.items() for x in ("-c", f"{k}={v}")], s.pglog, env)
            for _ in range(200):
                if subprocess.run([PGBIN + "/pg_isready", "-h", "127.0.0.1", "-p", str(s.pg), "-U", "shop"], capture_output=True).returncode == 0: break
                time.sleep(.05)
            s.rdlog = s.dir / "redis.log"; s.rdlog.touch()
            s.spawn([PY, HERE / "fakeredis_server.py", s.rd, s.rdlog, "r3dis-pass-word"], s.dir / "redis.out")
            wait_port(s.rd); return s
        except BaseException: s.__exit__(); raise
    def spawn(s, cmd, out, env=None):
        p = subprocess.Popen([str(c) for c in cmd], stdout=open(out, "a"), stderr=subprocess.STDOUT, env=env, cwd=s.dir); s.procs.append(p); return p
    def __exit__(s, *a):
        for p in reversed(s.procs): stop(p)
        shutil.rmtree(s.dir / 'db', ignore_errors=True)
    @contextlib.contextmanager
    def run_app(s, module, on, extra=None, args=()):
        tag = "on" if on else "off"; data = s.dir / f"data-{tag}"
        src = s.dir / f"proj-{tag}"; shutil.rmtree(src, ignore_errors=True); src.mkdir(); shutil.copy(HERE / "apps" / f"{module}.py", src)
        env = {**os.environ, **({} if on else {"PYTEST_VERSION": "0"}), "OPENHOOD_DATA": str(data), "OH_PORT": str(s.oh), "PG_PORT": str(s.pg), "RD_PORT": str(s.rd), "PYTHONUNBUFFERED": "1", **(extra or {})}
        p = s.spawn([PY, "-m", "uvicorn", f"{module}:app", "--app-dir", src, "--port", s.app, "--host", "127.0.0.1", *args], s.dir / f"app-{tag}.log", env)
        try:
            wait_port(s.app)
            if on: wait_port(s.oh)
            if on: s.ready()
            yield httpx.Client(base_url=f"http://127.0.0.1:{s.app}", timeout=20, limits=httpx.Limits(max_connections=40, max_keepalive_connections=40))
        finally: stop(p)
    def ready(s):
        "openhood reads the code first: calls made before that have no functions (run.traced = 0)"
        for _ in range(150):
            httpx.get(f"http://127.0.0.1:{s.app}/many/none/0"); time.sleep(.15)
            with contextlib.suppress(Exception):
                d = s.db(); r = d.execute("select traced from run order by id desc").fetchone(); d.close()
                if r and r[0]: return
        raise RuntimeError("openhood never traced a run")
    def saved(s, path=None, after=0, n=None, t=8):
        "runs saved for one path, waiting for n of them"
        end = time.time() + t
        while True:
            d = s.db(); rows = d.execute("select * from run where id > ? and (? is null or path = ?) order by id", (after, path, path)).fetchall(); d.close()
            if n is None or len(rows) >= n or time.time() > end: return rows
            time.sleep(.1)
    def last(s):
        d = s.db(); r = d.execute("select max(id) from run").fetchone()[0] or 0; d.close(); return r
    def calls(s, run):
        d = s.db(); q = '''select c.*, f.qualname, i.body inp, o.body out, x.body detail from call c join function_version v on v.id=c.version_id join function f on f.id=v.function_id
            join payload i on i.id=c.input_id left join payload o on o.id=c.output_id left join payload x on x.id=c.detail_id where c.run_id=? order by c.step'''
        r = d.execute(q, (run,)).fetchall(); d.close(); return r
    def external(s, run):
        "[(function, port, times)]"
        d = s.db(); r = d.execute('''select f.qualname, e.host, e.port, e.times, e.line_offset from external_call e join call c on c.run_id=e.run_id and c.step=e.step join function_version v on v.id=c.version_id
            join function f on f.id=v.function_id where e.run_id=? order by e.step, e.line_offset''', (run,)).fetchall(); d.close(); return [tuple(x) for x in r]
    def errors(s, run):
        d = s.db(); r = [dict(x) for x in d.execute("select * from error where run_id=? order by no", (run,))]; d.close(); return r
    def db(s):
        f = [x for x in (s.dir / "data-on").rglob("*") if x.is_file() and x.read_bytes()[:15] == b"SQLite format 3"]
        c = sqlite3.connect(f"file:{f[0]}?mode=ro", uri=True); c.row_factory = sqlite3.Row; return c
    def statements(s, since=0):
        """(pid, statement) list from the server's own log after byte offset."""
        out = []
        for l in s.pglog.read_bytes()[since:].decode().splitlines():
            m = re.match(r"[^|]*\|(\d+)\|[^|]*\|LOG:  (?:statement|execute [^:]*): (.*)", l)
            if m: out.append((m[1], m[2]))
        return out
    def redis_cmds(s, since=0): return [json.loads(l) for l in s.rdlog.read_bytes()[since:].splitlines()]
class Results:
    def __init__(s, name): s.name, s.rows = name, []
    def check(s, check, expected, actual, ok=None):
        st = ok if isinstance(ok, str) else ("pass" if (expected == actual if ok is None else ok) else "fail")
        s.rows.append({"check": f"{s.name}: {check}", "expected": expected, "actual": actual, "status": st})
        print(f"[{st}] {check}" + ("" if st == "pass" else f"\n    expected {str(expected)[:400]}\n    actual   {str(actual)[:600]}"), flush=True)
    def save(s):
        (HERE / "work").mkdir(exist_ok=True); (HERE / "work" / f"{s.name}.json").write_text(json.dumps(s.rows, indent=1, default=str))
