"""(a) latency while the dashboard's Runs page is polled as documented (1.5 s); (b) a route making one HTTP call to a local server."""
from lib import *
import threading
ext = Server("base", 20647, "t11_ext"); env = {"PERF_EXT": "http://127.0.0.1:20647/zero"}
S = {m: Server(m, p, f"t11_{m}", env=env) for m, p in (("base", 20648), ("on", 20649))}
rows = []
try:
    for p in S.values(): load(p.port, "/ext", 10, 1)
    r = {"base": [], "on": []}
    for k in range(6):
        for m in (("base", "on") if k % 2 else ("on", "base")):
            lat, _, b = load(S[m].port, "/ext", 40, 1); settle(S[m]); assert b == {b'200 {"ok":true}'}; r[m].append(st.median(lat))
    rows.append({"case": "1 HTTP call", **{m: spread(v) for m, v in r.items()}})
    print(rows[-1], flush=True)
    d = S["on"].dash; req(d, "/"); settle(S["on"]); load(S["on"].port, "/few", 900, 1); settle(S["on"])
    r = {"closed": [], "open": []}
    for k in range(6):
        for m in (("closed", "open") if k % 2 else ("open", "closed")):
            stop = threading.Event(); codes = []
            def poll():
                while True:
                    codes.append(req(d, "/api/runs?only=all&route=")[0])
                    if stop.wait(1.5): break
            if m == "open": th = threading.Thread(target=poll); th.start()
            lat, _, _ = load(S["on"].port, "/few", 800, 1); stop.set()
            if m == "open": th.join()
            settle(S["on"]); r[m].append((st.median(lat), max(lat)))
    rows.append({"case": "dashboard polled", **{m + "_p50": spread([x[0] for x in v]) for m, v in r.items()}, **{m + "_max": spread([x[1] for x in v]) for m, v in r.items()}, "poll_status": sorted(set(codes))})
    print(rows[-1], flush=True)
finally:
    for s in [*S.values(), ext]: s.stop()
add("t11_dashboard_ext", rows)
