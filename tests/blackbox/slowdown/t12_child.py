"""The helper process openhood starts: when, how long, what it uses, and what happens to it when the app stops."""
from lib import *
def kids(pid):
    try: return psutil.Process(pid).children(recursive=True)
    except psutil.Error: return []
def watch(label, cwd, target, secs, act, fresh=True):
    s = Server("on", 20649, "t12", target, cwd, fresh=fresh); t0 = time.perf_counter(); first = last = None; cpu = rss = 0; cmd = ""
    try:
        act(s)
        while time.perf_counter() - t0 < secs:
            k = kids(s.p.pid)
            for c in k:
                try: cpu = max(cpu, sum(c.cpu_times()[:2])); rss = max(rss, c.memory_info().rss / 1048576); cmd = " ".join(c.cmdline()[1:4])[-60:]
                except psutil.Error: pass
            if k: first = first or time.perf_counter() - t0; last = time.perf_counter() - t0
            elif last and time.perf_counter() - last - t0 > 1.5: break
            time.sleep(0.03)
    finally: s.stop()
    row = {"case": label, "child": cmd, "starts_after_s": first and round(first, 2), "ends_after_s": last and round(last, 2), "cpu_s": round(cpu, 2), "rss_mb": round(rss)}
    rows.append(row); print(row, flush=True)
rows = []
nothing = lambda s: None
opened = lambda s: req(s.dash, "/")
called = lambda s: req(s.port, "/few")
A = HERE / "app"; P3 = HERE / "proj300"
watch("1 file, left alone", A, "app:app", 5, nothing)
watch("1 file, a route called", A, "app:app", 5, called)
watch("1 file, dashboard opened", A, "app:app", 15, opened)
if P3.exists():
    watch("300 files, first start", P3, "main:app", 25, nothing)
    watch("300 files, started again", P3, "main:app", 25, nothing, False)
for i in range(3):
    s = Server("on", 20649, "t12", "app:app", A); k = []
    req(s.dash, "/"); t = time.perf_counter()
    while not k and time.perf_counter() - t < 4: k = kids(s.p.pid); time.sleep(0.02)
    time.sleep(0.3); k = [c for c in k if c.is_running()]; s.stop(); t = time.perf_counter(); alive = [c for c in k if c.is_running()]
    while any(c.is_running() and c.status() != "zombie" for c in alive) and time.perf_counter() - t < 20: time.sleep(0.05)
    row = {"case": "app stopped while the child works", "children": len(k), "alive_after_stop": len(alive), "lived_s": round(time.perf_counter() - t, 1) if alive else 0}
    rows.append(row); print(row, flush=True)
    for c in alive:
        if c.is_running(): c.kill()
add("t12_child", rows)
