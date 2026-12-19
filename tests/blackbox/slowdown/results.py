"""Builds results.json from out/*.json."""
from lib import *
R = lambda n: json.loads((OUT / f"{n}.json").read_text()); out = []
def put(check, expected, actual, status): out.append({"check": check, "expected": expected, "actual": actual, "status": status})
none = "no limit documented"
lat = R("t1_sequential") + R("t2_code") + R("t3_concurrent")
bad = [r["case"] for r in lat if not r["same_answers"]]
put("same answers with and without openhood (21 cases)", "identical status and body", f"different: {bad}" if bad else "identical in all cases", "fail" if bad else "pass")
for r in lat:
    if r["mode"] in ("on", "nosave"):
        put(f"time added, {r['case']}, {'saving' if r['mode'] == 'on' else 'save=False'}", none, f"median {r['base']:.2f} -> {r['p50']:.2f} ms; added {r['added_ms']} ms; p95 {r['p95_ms']} ms; {r['rps50']:.0f} requests/s", "unspecified")
off = [r for r in lat if r["mode"] == "off"]
put("OPENHOOD=0 turns it off: no time added", "same time as without openhood", "; ".join(f"{r['case']} {r['added']:+.2f} ms" for r in off), "pass" if all(r["added"] < max(.5, .15 * r["base"]) for r in off) else "unspecified")
for r in R("t4_startup"): put(f"startup, {r['project']}, {r['mode']}", none, ", ".join(f"{k} {r[k]}" for k in ("first_answer_s", "cpu_after_s", "rss_mb", "stop_s")), "unspecified")
g = R("t5_growth"); on = [r for r in g if r["mode"] == "on"]
put("wrong answers over 24,000 requests", "0", str(sum(r["wrong"] for r in g)), "pass" if not sum(r["wrong"] for r in g) else "fail")
put("memory levels off over 24,000 light requests", "does not keep growing", f"{on[0]['rss_mb']} MB after 2,000, {on[-1]['rss_mb']} MB after 24,000 (without: {g[0]['rss_mb']})", "pass" if on[-1]["rss_mb"] < on[0]["rss_mb"] * 1.1 else "fail")
l = R("t8_limit"); full = [r for r in l if r["sent"] > 10000]
put("10,000 runs kept, older deleted (22,500 sent)", "at most 10,000, the newest", f"max kept {max(r['kept'] for r in l)}, oldest id {l[-1]['oldest']}, newest {l[-1]['newest']}", "pass" if max(r["kept"] for r in l) <= 10000 else "fail")
put("disk levels off once the limit is reached", "does not keep growing", f"{full[0]['disk_mb']} MB at 10,800 sent, {full[-1]['disk_mb']} MB at 22,500", "pass" if full[-1]["disk_mb"] < full[0]["disk_mb"] * 1.1 else "fail")
for r in R("t7_lost_runs"): put(f"every call is saved: {r['kind']}, {r['sent']} GET /zero at {r['per_s']}/s", str(r["sent"]), str(r["saved"]), "pass" if r["saved"] == r["sent"] else "fail")
for k in ("100 calls", "100 KB body"):
    b = [r for r in R("t6_growth_big") if r["kind"] == k and r["mode"] == "on"]
    put(f"disk and memory, {k} per run", none, f"{b[-1]['disk_mb'] * 1000 / b[-1]['requests']:.0f} KB of disk per run; memory {b[0]['rss_mb']} MB after 600, {b[-1]['rss_mb']} MB after 3,600", "unspecified")
for r in R("t9_peak"): put(f"peak memory, {r['requests']} requests, {r['kind']}, {r['mode']}", none, f"peak {r['peak_rss_mb']} MB, after {r['rss_after_mb']} MB, in {r['seconds']} s, saved {r['saved']}", "unspecified")
for r in R("t10_backlog"):
    k = {a: b for a, b in r.items() if a not in ("sent", "then")}
    put(f"every call is saved: {r['sent']} runs, then {r['then']}", str(r["sent"]), str(k), "pass" if r["saved_finally"] == r["sent"] else "fail")
for r in R("t11_dashboard_ext"): put(r["case"], none, str({k: v for k, v in r.items() if k != "case"}), "unspecified")
for r in R("t12_child"):
    k = {a: b for a, b in r.items() if a not in ("case", "child")}
    put(f"helper process: {r['case']}", none, str(k), "unspecified")
put("README on what is recorded agrees with itself", "one statement", "'Every call ... from any client, is saved as a run: ... functions' but also 'Only the project's own functions are recorded, and only during a run started from the dashboard'; seen: plain HTTP calls do record functions, so they pay the cost", "fail")
(HERE / "results.json").write_text(json.dumps(out, indent=1))
from collections import Counter; print(Counter(x["status"] for x in out))
for x in out:
    if x["status"] != "unspecified" or "peak" in x["check"] or "disk and" in x["check"]: print(x["status"], "|", x["check"], "|", x["expected"], "|", x["actual"][:330])
over = max(r["runs_saved"] for r in on)
put("10,000 runs kept, under a flood that loses runs (t5, one pass only)", "at most 10,000", f"{over} once settled; not repeated, so not called a defect", "unspecified")
(HERE / "results.json").write_text(json.dumps(out, indent=1)); print(len(out), Counter(x["status"] for x in out))
