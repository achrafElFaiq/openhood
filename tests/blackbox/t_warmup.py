from harness import *
import shutil, json
fk = start_fakes()
for appname, mod, ap, dp in [("smoke", "smoke", 9193, 9194), ("core", "core", 9191, 9192)]:
    shutil.rmtree(BB + f"/data/warm_{mod}", ignore_errors=True)
    a = App(BB + f"/apps/{appname}", mod, ap, dp, data=BB + f"/data/warm_{mod}").start(wait_dash=False)
    t0 = time.time(); sent = []; ready_at = None
    try:
        path = "/hello/1" if mod == "smoke" else "/items/1"
        while time.time() - t0 < 60:
            k = len(sent); httpx.get(a.url(path + f"?q=w{k}")); sent.append((k, round(time.time() - t0, 2)))
            if ready_at is None:
                try:
                    if httpx.get(f"http://127.0.0.1:{dp}/api/runs", timeout=2).status_code == 200: ready_at = round(time.time() - t0, 2)
                except Exception: pass
            if ready_at and time.time() - t0 > ready_at + 2: break
            time.sleep(0.25)
        time.sleep(1)
        got = {json.loads(r["input"])["query"]["q"] for r in a.dash("/api/runs")["runs"]}
        lost = [(k, t) for k, t in sent if f"w{k}" not in got]
        print(mod, "dashboard ready at", ready_at, "s; sent", len(sent), "lost", len(lost), "lost window", (lost[0][1], lost[-1][1]) if lost else None)
        check(f"warm-up ({mod}): requests before dashboard ready are saved", f"0 lost of {len(sent)}", f"{len(lost)} lost, sent between {lost[0][1] if lost else '-'}s and {lost[-1][1] if lost else '-'}s after start; ready at {ready_at}s", not lost)
    finally: a.stop()
if fk: fk.terminate()
save("warmup")
