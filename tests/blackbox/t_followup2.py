from harness import *
import json, shutil
fk = start_fakes()
shutil.rmtree(BB + "/data/fu2", ignore_errors=True)
a = App(BB+"/apps/conc", "conc", 9196, 9197, data=BB + "/data/fu2", env={"BG": "0"}).start().ready()
FQ = marker_lines(BB+"/apps/conc/conc.py")["fast_q"]
try:
    for gap in (0.0, 0.05, 0.3):
        with httpx.Client() as c:
            for k in range(20):
                c.get(a.url("/e/fast"), params={"i": 2, "s": f"g{gap}-{k}"}); time.sleep(gap)
        time.sleep(1.5)
        runs = [r for r in a.dash("/api/runs")["runs"] if f'"g{gap}-' in (r["input"] or "")]
        times = []
        for r in runs:
            sv = a.dash("/api/saved", id=r["id"]); steps = {c["step"]: c for c in sv["calls"]}
            times.append(sum(e["times"] for e in sv["external"] if steps[e["step"]]["detail"]["head"] + e["line_offset"] == FQ))
        print(f"gap {gap}s: runs {len(runs)}, fast_q recorded per run: {times}, total {sum(times)}/200")
        check(f"C-level fast calls, 20 strictly sequential requests, gap {gap}s", "200/200", f"{sum(times)}/200 {times}", sum(times) == 200)
finally:
    a.stop()
    if fk: fk.terminate()
save("followup2")
