"""Documented: up to 10,000 runs are kept, older ones deleted. 22,500 requests in bursts small enough that none is lost."""
from lib import *
s = Server("on", 20641, "t8"); rows = []; f = None
try:
    for k in range(25):
        load(20641, "/few", 900, 2); settle(s); f = f or s.dbs()[0]
        c = sqlite3.connect(f"file:{f}?mode=ro", uri=True); n, lo, hi = c.execute("select count(*), min(id), max(id) from run").fetchone(); c.close()
        rows.append({"sent": (k + 1) * 900, "kept": n, "oldest": lo, "newest": hi, "disk_mb": round(s.disk(), 2), "rss_mb": round(s.rss(), 1)})
        if k % 4 == 0 or k > 9: print(rows[-1], flush=True)
finally: s.stop()
add("t8_limit", rows)
