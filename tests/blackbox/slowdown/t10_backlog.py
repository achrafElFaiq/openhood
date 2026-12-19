"""Runs of 5000 function calls, 4 at once: memory while saving is behind, then (a) wait for the end, (b) stop the app straight away."""
from lib import *
def saved(s):
    n = 0; alive = s.p.poll() is None
    for f in s.dbs():
        # once the app is stopped, open normally: SQLite must undo an unfinished write first
        c = sqlite3.connect(f"file:{f}?mode={'ro' if alive else 'rw'}", uri=True, timeout=30); n += c.execute("select count(*) from run join route on route.id=route_id where route.path='/many'").fetchone()[0]; c.close()
    return n
rows = []
for n, how in [(30, "wait"), (60, "wait"), (40, "stop"), (40, "stop"), (40, "stop")]:
    s = Server("on", 20646, "t10")
    try:
        t = time.perf_counter(); load(20646, "/many?n=5000", n, 4); t = time.perf_counter() - t
        row = {"sent": n, "then": how, "seconds": round(t, 1), "rss_end_mb": round(s.rss()), "saved_at_end": saved(s)}
        if how == "wait":
            t = time.perf_counter(); last, same = -1, 0
            while same < 4 and time.perf_counter() - t < 60:
                v = saved(s); same = same + 1 if v == last else 0; last = v; time.sleep(0.5)
            row |= {"drain_s": round(time.perf_counter() - t - 2, 1), "rss_drained_mb": round(s.rss())}
    finally: st_s = s.stop()
    left = [f.name for f in s.data.rglob("*-journal")]
    row |= {"stop_s": round(st_s, 1), "killed_by_test": getattr(s, "killed", False), "journal_left": left, "exit_code": s.p.returncode, "saved_finally": saved(s)}; rows.append(row); print(row, flush=True)

# the same stop with light runs: 900 requests, then stop at once
for rep in range(3):
    s = Server("on", 20646, "t10"); load(20646, "/many?n=5", 900, 1); st_s = s.stop()
    rows.append({"sent": 900, "then": "stop (5 calls per run)", "stop_s": round(st_s, 1), "exit_code": s.p.returncode, "saved_finally": saved(s)}); print(rows[-1], flush=True)
add("t10_backlog", rows)
