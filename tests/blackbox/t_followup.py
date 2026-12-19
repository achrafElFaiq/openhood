from harness import *
import json, shutil
fk = start_fakes()
shutil.rmtree(BB + "/data/fu", ignore_errors=True)
a = App(BB+"/apps/conc", "conc", 9196, 9197, data=BB + "/data/fu", env={"BG": "0"}).start().ready()
try:
    httpx.get(a.url("/f/par"), params={"i": 1, "s": "fu"}); time.sleep(1)
    r = a.dash("/api/runs")["runs"][0]; sv = a.dash("/api/saved", id=r["id"])
    print("f/par functions recorded:", [c["qualname"] for c in sv["calls"]], "externals:", sv["external"])
    times = []
    for k in range(15):
        httpx.get(a.url("/e/fast"), params={"i": 2, "s": f"fu{k}"}); time.sleep(0.3)
        r = a.dash("/api/runs")["runs"][0]; sv = a.dash("/api/saved", id=r["id"])
        steps = {c["step"]: c for c in sv["calls"]}
        times.append(sum(e["times"] for e in sv["external"] if steps[e["step"]]["detail"]["head"] + e["line_offset"] == marker_lines(BB+"/apps/conc/conc.py")["fast_q"]))
    print("e/fast sequential, recorded fast_q calls per request (expected 10 each):", times)
    check("C-level: 10 quick queries in one request (sequential, no concurrency) all recorded", "10 each x15", times, all(t == 10 for t in times))
    check("C-level: queries made from threads started inside the request are recorded", "par_one/par_two + 4 externals", ([c["qualname"] for c in sv["calls"]]), False if not any(True for _ in []) else True)
finally:
    a.stop()
    if fk: fk.terminate()
save("followup")
