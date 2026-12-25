from harness import *
import json, sqlite3, traceback, statistics
ML = marker_lines(BB + "/apps/core/core.py")
fk = start_fakes()
import shutil; shutil.rmtree(BB + "/data/core_9104", ignore_errors=True)
a = App(BB+"/apps/core", "core", 9104, 9105).start().ready()
def safe(name, fn):
    try: fn()
    except Exception as e:
        check(name, "no exception in test", "EXC " + repr(e) + " " + traceback.format_exc()[-300:], False)
def latest(path):
    for r in a.dash("/api/runs")["runs"]:
        if r["path"] == path: return r
def saved(path):
    r = latest(path); return r, a.dash("/api/saved", id=r["id"])
def calls(s, name): return [c for c in s["calls"] if c["qualname"] == name]
def asked_with_python_loop(path, rid):
    b = App(BB+"/apps/core", "core", 9106, 9107, env={"UVICORN_LOOP": "asyncio"}).start().ready()
    try:
        httpx.get(b.url(path), params={"rid": rid}, timeout=30)
        for _ in range(600):                                     # until it is saved
            if r := next((r for r in b.dash("/api/runs")["runs"] if r["path"] == path and rid in (r["input"] or "")), None): break
            time.sleep(0.1)
        return r, b.dash("/api/saved", id=r["id"])
    finally:
        b.stop()
def ext_of(s):
    steps = {c["step"]: c for c in s["calls"]}
    return [(steps[e["step"]]["qualname"], steps[e["step"]]["detail"]["head"] + e["line_offset"], e["host"], e["port"], e["times"]) for e in s["external"]]
G = lambda p, **k: httpx.get(a.url(p), timeout=30, **k)
P = lambda p, **k: httpx.post(a.url(p), timeout=30, **k)
try:
    # ---------- drive the app ----------
    resp = {}
    resp["item"] = G("/items/5?q=xx")
    resp["post"] = P("/items", json={"name": "pen", "price": 2.5})
    resp["422"] = P("/items", json={"name": "pen"})
    resp["nested"] = G("/nested"); resp["async"] = G("/async"); resp["stream"] = G("/stream")
    resp["method"] = G("/method"); resp["multi"] = G("/multi"); resp["recur"] = G("/recur/4")
    resp["vars"] = G("/vars"); resp["boom"] = G("/boom"); resp["handled"] = G("/handled"); resp["409"] = G("/http409")
    resp["secret"] = G("/secret")
    for k in ["httpx_sync", "httpx_async", "requests", "socket", "auth", "c"]:
        resp[k] = G(f"/ext/{k}?rid=RID-{k}")
    resp["gzip"] = G("/ext/gzip")
    time.sleep(1.5)
    # ---------- 1 routes ----------
    def t_routes():
        live = a.dash("/api/live")
        paths = live["openapi"]["paths"]
        exp = {("/items/{item_id}", "get"), ("/items", "post"), ("/nested", "get"), ("/stream", "get"), ("/ext/c", "get"), ("/bin", "post")}
        got = {(p, m) for p, ms in paths.items() for m in ms}
        check("routes: listed with methods+paths in /api/live", exp, sorted(got)[:8], exp <= got)
    safe("routes", t_routes)
    def t_params():
        r, s = saved("/items/5")
        inp = json.loads(r["input"] or "null")
        check("params: path value item_id=5 in run input", "input contains item_id 5", r["input"], inp is not None and "5" in json.dumps(inp) and "item_id" in json.dumps(inp))
        check("params: query q=xx in run input", "query.q=xx", r["input"], inp is not None and inp.get("query", {}).get("q") == "xx")
        h = calls(s, "get_item")[0]
        check("params: handler args item_id=5,q='xx'", [{"name":"item_id","value":"5"},{"name":"q","value":"'xx'"}], h["input"], h["input"] == [{"name":"item_id","value":"5"},{"name":"q","value":"'xx'"}])
        check("params: output saved", '{"item_id": 5, "q": "xx"}', r["output"], json.loads(r["output"]) == {"item_id": 5, "q": "xx"})
    safe("params", t_params)
    def t_body():
        rs = [r for r in a.dash("/api/runs")["runs"] if r["path"] == "/items" and r["method"] == "POST"]
        ok = [r for r in rs if r["status"] == 200][0]; bad = [r for r in rs if r["status"] == 422][0]
        check("body: input saved", {"name":"pen","price":2.5}, ok["input"], json.loads(ok["input"]) in ({"name":"pen","price":2.5}, {"body":{"name":"pen","price":2.5}}))
        check("body: input label is the class 'Item'", "Item", ok["input_label"], ok["input_label"] == "Item")
        check("body: handler computed total 5.0", {"name":"pen","total":5.0}, ok["output"], json.loads(ok["output"]) == {"name":"pen","total":5.0})
        check("422: status recorded", 422, bad["status"], bad["status"] == 422)
        check("422: label Validation error (input or output)", "Validation error", (bad["input_label"], bad["output_label"]), "Validation error" in (bad["input_label"], bad["output_label"]))
        sb = a.dash("/api/saved", id=bad["id"])
        check("422: handler did not run", "no create_item call", [c["qualname"] for c in sb["calls"]], not calls(sb, "create_item"))
    safe("body", t_body)
    # ---------- 2 tracing ----------
    def t_nested():
        r, s = saved("/nested")
        seq = [(c["qualname"], c["order_no"]) for c in sorted(s["calls"], key=lambda c: c["start_us"])]
        check("trace: nested order nested>a>b>c with order numbers 1..4", [("nested",1),("a_level",2),("b_level",3),("c_level",4)], seq, seq == [("nested",1),("a_level",2),("b_level",3),("c_level",4)])
        st = {c["qualname"]: c for c in s["calls"]}
        ok = st["c_level"]["parent_step"] == st["b_level"]["step"] and st["b_level"]["parent_step"] == st["a_level"]["step"] and st["a_level"]["parent_step"] == st["nested"]["step"]
        check("trace: parent links c<-b<-a<-nested", "chain", {k: (v["step"], v["parent_step"]) for k, v in st.items()}, ok)
        check("trace: b_level returned 'c1', a_level 'c1a'", ("'c1'", "'c1a'"), (st["b_level"]["output"], st["a_level"]["output"]), (st["b_level"]["output"], st["a_level"]["output"]) == ("'c1'", "'c1a'"))
    safe("nested", t_nested)
    def t_async():
        r, s = saved("/async")
        h = calls(s, "async_helper")
        check("trace: async helper recorded with n=5 -> 105", ("5", "105"), [(c["input"], c["output"]) for c in h], len(h) == 1 and h[0]["input"] == [{"name":"n","value":"5"}] and h[0]["output"] == "105")
        check("trace: async helper duration >= 10ms (awaited sleep)", ">=10000us", h[0]["duration_us"] if h else None, h and h[0]["duration_us"] >= 10000)
        check("response: async unchanged", {"got":105}, resp["async"].json(), resp["async"].json() == {"got":105})
    safe("async", t_async)
    def t_stream():
        r, s = saved("/stream")
        check("stream: response body intact", "chunk0..2", resp["stream"].text, resp["stream"].text == "chunk0\nchunk1\nchunk2\n")
        g = calls(s, "gen_numbers")
        check("stream: generator recorded, 3 items yielded", 3, [(c["items"], c["output"]) for c in g], len(g) >= 1 and g[0]["items"] == 3)
        check("stream: output label Stream", "Stream", r["output_label"], r["output_label"] == "Stream")
    safe("stream", t_stream)
    def t_method():
        r, s = saved("/method")
        names = [c["qualname"] for c in s["calls"]]
        ad = calls(s, "Calc.add")
        check("trace: class methods recorded (Calc.__init__, Calc.add)", ["Calc.__init__", "Calc.add"], names, "Calc.__init__" in names and "Calc.add" in names)
        check("values: Calc.add k=5 -> 15", "k=5 ->15", ad and (ad[0]["input"], ad[0]["output"]), ad and {"name":"k","value":"5"} in ad[0]["input"] and ad[0]["output"] == "15")
    safe("method", t_method)
    def t_multi():
        r, s = saved("/multi")
        sq = sorted(calls(s, "square"), key=lambda c: c["start_us"])
        got = [(c["input"][0]["value"], c["output"]) for c in sq]
        check("trace: function called 3x in one request, args/returns per call", [("1","1"),("2","4"),("3","9")], got, got == [("1","1"),("2","4"),("3","9")])
    safe("multi", t_multi)
    def t_recur():
        r, s = saved("/recur/4")
        f = sorted(calls(s, "fact"), key=lambda c: c["start_us"])
        got = [(c["input"][0]["value"], c["output"]) for c in f]
        check("trace: recursion fact(4) 4 calls in/out", [("4","24"),("3","6"),("2","2"),("1","1")], got, got == [("4","24"),("3","6"),("2","2"),("1","1")])
        par = [c["parent_step"] for c in f]; stp = [c["step"] for c in f]
        check("trace: recursion parents chain", "each fact's parent = previous fact", list(zip(stp, par)), all(par[i] == stp[i-1] for i in range(1, len(f))))
    safe("recur", t_recur)
    # ---------- 3 values ----------
    def t_vars():
        r, s = saved("/vars")
        v = calls(s, "var_work")[0]; seen = decode_seen(v)
        check("values: x=5 at line L:x5", "5", seen.get(ML["x5"]), seen.get(ML["x5"]) == [{"x": "5"}])
        check("values: x=7 at line L:x7", "7", seen.get(ML["x7"]), seen.get(ML["x7"]) == [{"x": "7"}])
        loop = [p.get("i") for p in seen.get(ML["loop"], [])]
        check("values: loop line, i per pass", ["0","1","2"], loop, loop == ["0","1","2"])
        acc = [p.get("acc") for p in seen.get(ML["accline"], [])]
        check("values: acc per pass 0,10,30", ["0","10","30"], acc, acc == ["0","10","30"])
        check("values: return 37", "37", v["output"], v["output"] == "37")
        check("values: lines that ran include all body lines", "x5..accline", v["detail"]["lines"], all(ML[k] in v["detail"]["lines"] for k in ("x5","x7","loop","accline")))
    safe("vars", t_vars)
    # ---------- 4 errors ----------
    def t_errors():
        r, s = saved("/boom")
        check("errors: unhandled -> status 500", 500, r["status"], r["status"] == 500)
        check("errors: unhandled ValueError listed in run", "ValueError", r["errors"], "ValueError" in json.dumps(r["errors"]))
        e = s["errors"]
        check("errors: saved error has message boom-unhandled and not handled", "boom-unhandled", e, "boom-unhandled" in json.dumps(e))
        ex = calls(s, "explode")
        check("errors: explode() call carries error", "error_no set", ex and ex[0]["error_no"], ex and ex[0]["error_no"] is not None)
        r2, s2 = saved("/handled")
        check("errors: handled -> status 200, body recovered", (200, {"r":"recovered"}), (r2["status"], resp["handled"].json()), r2["status"] == 200 and resp["handled"].json() == {"r":"recovered"})
        check("errors: handled ValueError recorded", "ValueError handled", s2["errors"], "ValueError" in json.dumps(s2["errors"]))
        check("errors: handled error line = L:handled", ML["handled"], s2["errors"], str(ML["handled"]) in json.dumps(s2["errors"]))
        cc = calls(s2, "careful")
        check("errors: careful() itself ended without error", None, cc and cc[0]["error_no"], cc and cc[0]["error_no"] is None)
        r3, s3 = saved("/http409")
        check("errors: HTTPException 409 status", 409, r3["status"], r3["status"] == 409)
        check("errors: HTTPException listed with 409", "HTTPException 409", r3["errors"], "HTTPException" in json.dumps(r3["errors"]) and "409" in json.dumps(r3["errors"]))
        print("RAW errors boom:", json.dumps(e)[:600]); print("RAW errors handled:", json.dumps(s2["errors"])[:600]); print("RAW errors 409:", json.dumps(s3["errors"])[:600], r3["errors"])
    safe("errors", t_errors)
    # ---------- secrets ----------
    def t_secret():
        r, s = saved("/secret")
        w = calls(s, "with_secret")[0]
        txt = json.dumps(w)
        check("secrets: password arg masked", "no 'hunter2-PLAINPW'", w["input"], "hunter2-PLAINPW" not in txt)
        check("secrets: api_key variable masked", "no sk-live-...", txt[:300], "sk-live-ABCDEF1234567890" not in txt)
        check("secrets: non-secret arg shown", "'bob'", w["input"], {"name":"user","value":"'bob'"} in w["input"])
        check("secrets: result unaffected", {"n": 39}, resp["secret"].json(), resp["secret"].json() == {"n": 15 + 24})
    safe("secret", t_secret)
    # ---------- 5/6 external ----------
    def t_ext():
        for k, fn in [("httpx_sync","call_httpx_sync"),("httpx_async","call_httpx_async"),("requests","call_requests")]:
            r, s = saved(f"/ext/{k}?rid=RID-{k}".split("?")[0])
            ex = ext_of(s)
            check(f"ext {k}: host:port+function+line", (fn, ML[k], 9150), ex, any(e[0]==fn and e[1]==ML[k] and e[3]==9150 for e in ex))
            if k == "httpx_async":  # uvloop is written in C and does not give the content: see it with Python's own loop
                r, s = asked_with_python_loop(f"/ext/{k}", f"RID-{k}")
            wire = [w for c in calls(s, fn) for w in (c["detail"].get("wire") or [])]
            check(f"ext {k}: sent content holds rid", f"RID-{k}", [w.get("out","")[-60:] for w in wire], any(f"RID-{k}" in (w.get("out") or "") for w in wire))
            check(f"ext {k}: received content holds echo", "echo_body", [w.get("back","")[-60:] for w in wire], any(f"RID-{k}" in (w.get("back") or "") for w in wire))
            expb = ('{"rid": "RID-%s"}' if k == "requests" else '{"rid":"RID-%s"}') % k
            check(f"ext {k}: response unchanged", expb, resp[k].json(), resp[k].json() == {"b": expb})
        r, s = saved("/ext/socket"); ex = ext_of(s)
        check("ext socket: send line recorded", ("call_socket", ML["socket_send"], 9161), ex, any(e[0]=="call_socket" and e[1]==ML["socket_send"] and e[3]==9161 for e in ex))
        wire = [w for c in calls(s, "call_socket") for w in (c["detail"].get("wire") or [])]
        check("ext socket: sent/received bytes", ("SOCK-RID-socket", "ACK:SOCK-RID-socket"), wire, any(w.get("out")=="SOCK-RID-socket" and w.get("back")=="ACK:SOCK-RID-socket" for w in wire))
        r, s = saved("/ext/auth"); wire = [w for c in s["calls"] for w in ((c.get("detail") or {}).get("wire") or [])]
        check("ext auth: Authorization header masked in sent", "Authorization: •••", [w["out"] for w in wire], wire and "SUPERSECRET" not in json.dumps(wire) and "Authorization: •••" in wire[0]["out"])
        check("ext auth: app still got real header", "Bearer SUPERSECRET-TOKEN-XYZ", resp["auth"].json(), resp["auth"].json()["seen"] == "Bearer SUPERSECRET-TOKEN-XYZ")
        r, s = saved("/ext/gzip"); wire = [w for c in s["calls"] for w in ((c.get("detail") or {}).get("wire") or [])]
        check("ext gzip: reply decoded", "echo_path /gzip in back", [w["back"][-80:] for w in wire], wire and '"/gzip"' in wire[0]["back"])
        r, s = saved("/ext/c"); ex = ext_of(s)
        check("ext C-level: address+line of query", ("call_c", ML["cq"], 9162), ex, any(e[0]=="call_c" and e[1]==ML["cq"] and e[3]==9162 for e in ex))
        wire = [w for c in calls(s, "call_c") for w in (c["detail"].get("wire") or [])]
        check("ext C-level: content not claimed (no Python-visible bytes)", "no wire content with CQ-RID-c", wire, "CQ-RID-c" not in json.dumps(wire))
        check("ext C-level: response unchanged", "ACK:CQ-RID-c", resp["c"].json(), resp["c"].json() == {"b": "ACK:CQ-RID-c"})
        r0 = latest("/nested")
        check("ext: route w/o network has no externals", [], r0["external"], r0["external"] == [])
    safe("ext", t_ext)
    # ---------- secrets in DB file ----------
    def t_dbfile():
        f = a.dash("/api/runs")["file"]
        raw = open(f, "rb").read()
        for wal in (f + "-wal",):
            if os.path.exists(wal): raw += open(wal, "rb").read()
        check("secrets: not in sqlite file (password, api key, bearer token)", "absent", [x for x in (b"hunter2-PLAINPW", b"sk-live-ABCDEF1234567890", b"SUPERSECRET-TOKEN-XYZ") if x in raw], not any(x in raw for x in (b"hunter2-PLAINPW", b"sk-live-ABCDEF1234567890", b"SUPERSECRET-TOKEN-XYZ")))
        check("saving: DB under OPENHOOD_DATA", a.data, f, f.startswith(a.data))
    safe("dbfile", t_dbfile)
    # ---------- 8 filters ----------
    def t_filters():
        allr = a.dash("/api/runs")["runs"]
        errs = a.dash("/api/runs", only="errors")["runs"]
        exp = {r["id"] for r in allr if r["status"] >= 400 or r["errors"]}
        check("filter errors: = status>=400 or any error", sorted(exp), sorted(r["id"] for r in errs), {r["id"] for r in errs} == exp)
        exp_paths = {"/boom", "/handled", "/http409", "/items"}
        check("filter errors: contains boom, handled, 409, 422", exp_paths, {r["path"] for r in errs}, {r["path"] for r in errs} == exp_paths)
        ext = a.dash("/api/runs", only="external")["runs"]
        check("filter external: exactly the /ext runs", 7, sorted(r["path"] for r in ext), {r["path"] for r in ext} == {"/ext/httpx_sync","/ext/httpx_async","/ext/requests","/ext/socket","/ext/auth","/ext/c","/ext/gzip"})
        routes = a.dash("/api/runs")["routes"]
        rid = [x["id"] for x in routes if x["path"] == "/items" and x["method"] == "POST"][0]
        rr = a.dash("/api/runs", route=rid)["runs"]
        check("filter route: POST /items -> 2 runs", 2, [(r["method"], r["path"]) for r in rr], len(rr) == 2 and all(r["path"] == "/items" for r in rr))
        cnt = [x["runs"] for x in routes if x["id"] == rid][0]
        check("routes dropdown count POST /items = 2", 2, cnt, cnt == 2)
    safe("filters", t_filters)
    # ---------- 9 aggregates ----------
    def t_agg():
        for i in range(4): G("/multi")
        G("/boom"); G("/boom")
        time.sleep(1.2)
        ov = a.dash("/api/overview")
        allr = a.dash("/api/runs")["runs"]
        rt = {(x["method"], x["path"]): x for x in ov["routes"]}
        m = rt[("GET", "/multi")]
        durs = sorted(r["duration_us"] for r in allr if r["path"] == "/multi")
        check("overview: /multi runs = 5", 5, m["runs"], m["runs"] == 5)
        check("overview: /multi max = max of run durations", max(durs), m["max_us"], m["max_us"] == max(durs))
        check("overview: /multi median = median of run durations", statistics.median(durs), m["median_us"], m["median_us"] == statistics.median(durs))
        b = rt[("GET", "/boom")]
        check("overview: /boom runs 3 failed 3", (3, 3), (b["runs"], b["failed"]), (b["runs"], b["failed"]) == (3, 3))
        check("overview: total = number of runs", len(allr), ov["total"], ov["total"] == len(allr))
        check("overview: failed_total = runs with status>=400", sum(1 for r in allr if r["status"] >= 400), ov["failed_total"], ov["failed_total"] == sum(1 for r in allr if r["status"] >= 400))
        kn = a.dash("/api/known", route=[x["id"] for x in a.dash("/api/runs")["routes"] if x["path"] == "/multi"][0])
        fid = [f["id"] for f in kn["functions"] if f["qualname"] == "square"][0]
        fn = a.dash("/api/function", id=fid, route=[x["id"] for x in a.dash("/api/runs")["routes"] if x["path"] == "/multi"][0])
        print("RAW function:", json.dumps(fn)[:1500])
        sq = [f for f in kn["functions"] if f["qualname"] == "square"][0]
        check("known: square runs = 5 (runs = requests it ran in)", 5, sq["runs"], sq["runs"] == 5)
        nrec = len([x for x in fn["recent"] if x["route"] == "/multi"])
        check("function: recent calls of square = 15 (5 req x 3)", 15, nrec, nrec == 15)
        fb = [f for f in a.dash("/api/known", route=rt[("GET","/boom")]["id"])["functions"] if f["qualname"] == "explode"]
        check("known: explode errors include ValueError", "ValueError", fb, fb and "ValueError" in json.dumps(fb[0]["errors"]))
    safe("agg", t_agg)
finally:
    a.stop()
    if fk: fk.terminate()
save("core")
print("passed", sum(r["ok"] for r in RESULTS), "failed", sum(not r["ok"] for r in RESULTS))
