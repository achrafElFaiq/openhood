"""Failures, retries, cut streams, clients that leave, big answers, keys in prompts, human-in-the-loop."""
import anthropic, openai
from common import *
with Env("t3", 20270, args=("--loop", "asyncio")) as e:
    c = ready(e); n = 0
    def both(path, body, port=None):
        """answer with and without openhood; a broken connection is an answer too"""
        out = []
        for p in (e.app, e.plain):
            b = json.loads(json.dumps(body).replace("ID", str(p)))
            try:
                with c.stream("POST", f"http://127.0.0.1:{p}{path}", json=b) as r:
                    txt = ""
                    try:
                        for t in r.iter_text(): txt += t
                        out.append((r.status_code, txt))
                    except httpx.HTTPError as x: out.append((r.status_code, txt, type(x).__name__))
            except httpx.HTTPError as x: out.append((type(x).__name__,))
        return out
    def run(name, path, body, same=True):
        global n; a, b = both(path, body); n += 1; settle(e, n); rs = load(e)
        if same: check(f"{name}: same answer without openhood", b, a)
        check(f"{name}: saved", n, len(rs)); return a, rs[-1]
    who = lambda r, s: next((q["name"] for q in r["calls"] if q["step"] == s), None)
    errs = lambda r: [(q["exception"].split(".")[-1], q["code"], who(r, q["raised_step"]), who(r, q["caught_step"]), q["escaped"]) for q in r["errors"]]
    # ground truth for the class names: the same SDK, here
    def real(f):
        try: f()
        except Exception as x: return type(x).__name__
    oa = openai.OpenAI(api_key="made-up", base_url=f"http://127.0.0.1:{e.oa}/v1"); an = anthropic.Anthropic(api_key="made-up", base_url=f"http://127.0.0.1:{e.an}")
    msg = lambda t: {"model": "m", "messages": [{"role": "user", "content": t}]}

    a, r = run("401 not handled", "/openai/achat", {"prompt": "MKa [status=401]"})
    check("401 not handled: status", (500, 500), (a[0], r["status"]))
    check("401 not handled: error (class, code, raised in, handled by, left the app)", [(real(lambda: oa.chat.completions.create(**msg("[status=401]"))), 401, "aask", None, 1)], errs(r))
    check("401 not handled: external call kept", 1, len(r["ext"]))
    a, r = run("400 handled", "/anthropic/guarded", {"prompt": "MKb [status=400]"})
    check("400 handled: error", [(real(lambda: an.messages.create(max_tokens=9, **msg("[status=400]"))), 400, "aclaude", "claude_guarded", 0)], errs(r))
    a, r = run("429 then ok", "/openai/achat", {"prompt": "MKc [flaky=fID]"})
    got = sum("flaky=f" + str(e.app) in t["user"] for t in e.truth()); check("429 then ok: the model got 2 requests (test sanity)", 2, got)
    check("429 then ok: the project's functions saw no error", [], errs(r))
    wires = "".join(str(w["out"]) + str(w["back"]) for q in r["calls"] for w in q["detail"].get("wire", []))
    check("429 then ok: Sent/Received hold both tries", (2, True, True), (wires.count("POST /v1/"), "429" in wires, "200 OK" in wires))
    a, r = run("529 three times", "/anthropic/achat", {"prompt": "MKd [status=529]"})
    check("529 three times: error", [(real(lambda: an.messages.create(max_tokens=9, **msg("[status=529]"))), 529, "aclaude", None, 1)], errs(r))

    a, r = run("model cuts the stream", "/openai/stream", {"prompt": "MKe a b c d [cut]"})
    check("model cuts the stream: run", (200, "astream", None, 1), (r["status"], *([x[2:] for x in errs(r)] or [("none",)])[0]))
    check("model cuts the stream: items given before the cut", 2, next(q["items"] for q in r["calls"] if q["name"] == "astream"))
    check("model cuts the stream: output saved up to the cut", True, a[1].strip() in str(r["output"]) and bool(a[1]))

    # a client that leaves in the middle of a stream
    for path in ("/openai/stream", "/anthropic/stream"):
        with c.stream("POST", f"http://127.0.0.1:{e.app}{path}", json={"prompt": "MKf " + "w " * 40 + "[gap=0.1]"}) as s:
            for i, _ in enumerate(s.iter_text()):
                if i == 3: break
        n += 1; settle(e, n); r = load(e)[-1]
        check(f"client leaves {path}: run saved and marked stopped", (n, 1), (len(load(e)), r["stopped"]))
        it = [q["items"] for q in r["calls"] if "stream" in q["name"] and q["items"] is not None]
        check(f"client leaves {path}: items are those given, not all 42", True, bool(it) and 3 <= it[0] < 20)

    a, r = run("700 KB stream", "/openai/stream", {"prompt": "MKg [long=350000]"})
    check("700 KB stream: whole answer arrived", 700000 + len("echo: MKg"), len(a[1]))
    check("700 KB stream: size saved", len(a[1]), r["output_size"])
    w = [w for q in r["calls"] for w in q["detail"].get("wire", []) if "POST" in str(w["out"])]
    check("700 KB stream: network content kept (characters), about 256 KB in the documentation", "more than 100000", len(w[0]["back"]) if w else 0, "pass" if w and len(w[0]["back"]) > 100_000 else "fail")
    chunks = (700000 + len("echo: MKg") + 399) // 400
    check("700 KB stream: number of items", chunks, next(q["items"] for q in r["calls"] if q["name"] == "astream"))

    key = "sk-ant-api03-FAKEfakeFAKEfakeFAKEfake0123456789"
    a, r = run("key pasted in a prompt", "/openai/chat", {"prompt": f"my key is {key} MKh"})
    check("key pasted in a prompt: the answer is not changed", True, key in a[1]); check("key pasted in a prompt: not in the saved files", [], leaked(e))
    a, r = run("key pasted in a prompt, streamed", "/openai/stream", {"prompt": f"my key is {key} MKi"})
    check("key pasted in a prompt, streamed: not in the saved files", [], leaked(e))

    a, r = run("graph pauses for a human", "/graph/human/t1", {"prompt": "MKj"})
    check("graph pauses for a human: errors listed for a normal pause", "nothing in the documentation", errs(r), "unspecified")
    a, r = run("graph node fails", "/graph/run", {"prompt": "split MKk [status=401]"})
    check("graph node fails: status and error class, left the app", (500, {"AuthenticationError"}, True), (r["status"], {x[0] for x in errs(r)}, any(x[4] for x in errs(r))))

    for p in e.procs[:2]: p.terminate(); p.wait(8)
    a, r = run("model down", "/openai/guarded", {"prompt": "MKl"})
    check("model down: error", [("APIConnectionError", None, "aask", None, 1)], errs(r))
    check("model down: address shown", "nothing was sent: nothing in the documentation", [(q["host"], q["port"]) for q in r["ext"]], "unspecified")
save("t3")
