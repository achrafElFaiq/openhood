"""First calls after start: are their functions and errors saved like those of later calls? 3 fresh starts."""
import json, os, pathlib, signal, sqlite3, subprocess, sys, time, shutil, urllib.request as u
H = pathlib.Path(__file__).resolve().parent; res = []
for i in range(3):
    d = H/"tmp"/f"t0_{i}"; shutil.rmtree(d, ignore_errors=True); (d/"data").mkdir(parents=True)
    env = {**os.environ, "OPENHOOD_DATA": str(d/"data"), "DASH_PORT": str(20591+2*i), "PYTHONDONTWRITEBYTECODE": "1"}
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--port", str(20590+2*i)], cwd=H/"apps/tiny", env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sent = []; t0 = None
    while len(sent) < 40:
        try: ok = u.urlopen(f"http://127.0.0.1:{20590+2*i}/a", timeout=5).read() == b"1"
        except OSError: time.sleep(.02); continue
        t0 = t0 or time.time(); sent.append(round(time.time()-t0, 2)); time.sleep(.1)
    time.sleep(2); db = next((d/"data").rglob("runs.db")); c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = c.execute("select r.id, r.traced, (select count(*) from call where run_id=r.id), (select count(*) from error where run_id=r.id) from run r order by r.id").fetchall()
    p.send_signal(signal.SIGTERM); p.wait()
    bad = [k for k, r in enumerate(rows) if r[2] != 2 or r[3] < 1]
    res.append({"check": f"start {i+1}: all 40 first calls saved with their 2 functions and 1 error", "expected": "40 of 40",
      "actual": f"{40-len(bad)} of {len(rows)}; incomplete: calls sent 0 to {sent[bad[-1]] if bad else 0} s after the first answer", "status": "fail" if bad or len(rows) != 40 else "pass"})
    print(res[-1])
(H/"out").mkdir(exist_ok=True); (H/"out/t0_startup.json").write_text(json.dumps(res, indent=1))
