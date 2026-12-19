from lib import *
def project(nfiles):
    d = HERE / f"proj{nfiles}"; shutil.rmtree(d, ignore_errors=True); (d / "pkg").mkdir(parents=True)
    (d / "pkg/__init__.py").write_text("")
    for i in range(nfiles):
        imp = f"from pkg.m{i-1} import f{i-1}_0\n" if i else ""
        call = f"f{i-1}_0(x)" if i and i % 20 else "x"
        (d / f"pkg/m{i}.py").write_text("from fastapi import APIRouter\nrouter = APIRouter()\n" + imp + f"def f{i}_0(x):\n    return {call}\n" +
            "".join(f"def f{i}_{j}(x):\n    y = f{i}_{j-1}(x)\n    return y + {j}\n" for j in range(1, 20)) + f"@router.get('/r{i}')\ndef r{i}(x: int = 1):\n    return f{i}_19(x)\n")
    (d / "main.py").write_text("import os\nfrom fastapi import FastAPI\n" + "".join(f"from pkg import m{i}\n" for i in range(nfiles)) + "app = FastAPI()\n" +
        "".join(f"app.include_router(m{i}.router)\n" for i in range(nfiles)) + "@app.get('/health')\ndef health(): return {}\nif os.environ['PERF_MODE'] != 'base':\n    from openhood import openhood\n    openhood(app, port=int(os.environ['PERF_DASH']))\n")
    return d
rows = []
for label, target, cwd, n in [("1 file", "app:app", HERE / "app", 7), ("50 files, 1000 functions", "main:app", project(50), 5), ("300 files, 6000 functions", "main:app", project(300), 3)]:
    acc = {}
    for r in range(n):
        for m, fresh in [("base", True), ("on", True), ("on-again", False), ("off", True)]:
            s = Server(m.split("-")[0], 20620, f"t4_{m.split('-')[0]}", target, cwd, fresh=fresh)
            c = s.cpu(); w = settle(s, 45); c2 = s.cpu(); rss = s.rss(); stop = s.stop()
            acc.setdefault(m, []).append((s.ready, w, c2 - c, rss, stop))
    for m, v in acc.items():
        row = {"project": label, "mode": m, **{k: spread([x[i] for x in v]) for i, k in enumerate(["first_answer_s", "busy_after_s", "cpu_after_s", "rss_mb", "stop_s"])}}
        rows.append(row); print(row, flush=True)
add("t4_startup", rows)
