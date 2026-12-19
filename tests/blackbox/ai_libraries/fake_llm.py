"""Local fake LLM: OpenAI (chat, responses, embeddings) and Anthropic (messages) wire formats.
The answer depends only on the request. Control words in the LAST user text:
  [delay=0.2] [tools] [status=401] [flaky=ID] (429 first, then ok) [cut] (connection dropped mid-stream) [long=N] [gap=0.05]
Every request is appended to $LLM_LOG as a JSON line: the ground truth."""
import asyncio, gzip, json, os, re, sys, time, itertools
import uvicorn
from starlette.applications import Starlette
from starlette.responses import JSONResponse, StreamingResponse, Response
from starlette.routing import Route

LOG = open(os.environ["LLM_LOG"], "a", buffering=1)
PORT = int(sys.argv[1]); seen = {}; n = itertools.count(1)

def text_of(c):
    if isinstance(c, str): return c
    return " ".join(b.get("text", "") for b in c or [] if isinstance(b, dict))

def ctl(t, k, d=None):
    m = re.search(rf"\[{k}(?:=([^\]]*))?\]", t)
    return d if not m else (m.group(1) if m.group(1) is not None else True)

def clean(t): return re.sub(r"\s*\[[^\]]*\]", "", t).strip()
def j(o): return json.dumps(o, separators=(",", ":"))

async def prep(req):
    b = await req.json()
    msgs = b.get("messages") or b.get("input") or []
    if isinstance(msgs, str): msgs = [{"role": "user", "content": msgs}]
    if msgs and isinstance(msgs[0], str): msgs = [{"role": "user", "content": " ".join(msgs)}]
    users = [text_of(m.get("content")) for m in msgs if m.get("role") == "user"]
    users = [u for u in users if u.strip()]
    u = users[-1] if users else ""
    results = []
    for m in msgs:
        if m.get("role") == "tool": results.append(text_of(m["content"]))
        if m.get("type") == "function_call_output": results.append(str(m["output"]))
        if isinstance(m.get("content"), list):
            results += [text_of(x.get("content")) for x in m["content"] if isinstance(x, dict) and x.get("type") == "tool_result"]
    rec = {"t": time.time(), "port": PORT, "path": req.url.path, "user": u, "marks": sorted(set(re.findall(r"MK\w+", u))),
           "stream": bool(b.get("stream")), "auth": req.headers.get("authorization") or req.headers.get("x-api-key"),
           "nbody": len(await req.body()), "tool_results": results, "status": 200}
    if d := ctl(u, "delay"): await asyncio.sleep(float(d))
    st = int(ctl(u, "status", 0))
    f = ctl(u, "flaky")
    if f and seen.setdefault(f, 0) < 1: st = 429
    if f: seen[f] += 1
    rec["status"] = st or 200
    LOG.write(j(rec) + "\n")
    return b, u, results, st

def answer(u, results):
    s = f"echo: {clean(u)}" + (f" | tools: {'; '.join(results)}" if results else "")
    return s + " x" * int(ctl(u, "long", 0))

def words(s, size=0):
    w = re.findall(r"\S+\s*", s)
    return w if len(w) < 400 else [s[i:i+400] for i in range(0, len(s), 400)]

def pick_tools(b, u, results, name=lambda t: (t.get("function") or t)["name"]):
    if results or not b.get("tools"): return []
    names = [name(t) for t in b["tools"]]
    forced = b.get("tool_choice")
    if isinstance(forced, dict): return [(forced.get("function") or forced).get("name") or names[0]]
    if forced in ("any", "required"): return names[:1]
    return names[:2] if ctl(u, "tools") else []

def args_for(name, u):
    if name.lower().startswith("verdict"): return {"label": "ok", "score": 7}
    return {"city": "Paris"} if "weather" in name else {"a": 2, "b": 3}

def sse(gen): return StreamingResponse(gen, media_type="text/event-stream")
async def gap(u): await asyncio.sleep(float(ctl(u, "gap", 0)))
class Cut(Exception): pass

async def chat(req):
    b, u, res, st = await prep(req)
    if st: return JSONResponse({"error": {"message": f"fake {st}", "type": "fake", "code": None}}, st, headers={"retry-after-ms": "20"})
    i = "chatcmpl-fake"; base = {"id": i, "created": 1, "model": b["model"]}
    calls = [{"index": k, "id": f"call_{k}", "type": "function", "function": {"name": nm, "arguments": j(args_for(nm, u))}} for k, nm in enumerate(pick_tools(b, u, res))]
    txt = answer(u, res)
    if b.get("response_format", {}).get("type") == "json_schema": txt = j({"label": "ok", "score": 7})
    usage = {"prompt_tokens": 5, "completion_tokens": 7, "total_tokens": 12}
    if not b.get("stream"):
        m = {"role": "assistant", "content": None if calls else txt, "refusal": None}
        if calls: m["tool_calls"] = [{k: v for k, v in c.items() if k != "index"} for c in calls]
        o = {**base, "object": "chat.completion", "choices": [{"index": 0, "message": m, "logprobs": None, "finish_reason": "tool_calls" if calls else "stop"}], "usage": usage}
        if "gzip" in req.headers.get("accept-encoding", ""):   # the real API compresses
            return Response(gzip.compress(j(o).encode()), media_type="application/json", headers={"content-encoding": "gzip"})
        return JSONResponse(o)
    def ev(delta, fin=None): return "data: " + j({**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta, "logprobs": None, "finish_reason": fin}]}) + "\n\n"
    async def g():
        yield ev({"role": "assistant", "content": None if calls else ""})
        if calls:
            for c in calls:
                yield ev({"tool_calls": [{**c, "function": {"name": c["function"]["name"], "arguments": ""}}]})
                a = c["function"]["arguments"]
                for p in (a[:4], a[4:]):
                    yield ev({"tool_calls": [{"index": c["index"], "function": {"arguments": p}}]}); await gap(u)
        else:
            for k, w in enumerate(words(txt)):
                if ctl(u, "cut") and k == 2: await asyncio.sleep(.05); raise Cut()
                yield ev({"content": w}); await gap(u)
        yield ev({}, "tool_calls" if calls else "stop")
        if (b.get("stream_options") or {}).get("include_usage"): yield "data: " + j({**base, "object": "chat.completion.chunk", "choices": [], "usage": usage}) + "\n\n"
        yield "data: [DONE]\n\n"
    return sse(g())

async def responses(req):
    b, u, res, st = await prep(req)
    if st: return JSONResponse({"error": {"message": f"fake {st}"}}, st)
    txt = answer(u, res)
    item = {"id": "msg_1", "type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": txt, "annotations": []}]}
    tools = pick_tools(b, u, res)
    out = [{"id": f"fc_{k}", "type": "function_call", "call_id": f"call_{k}", "name": nm, "arguments": j(args_for(nm, u)), "status": "completed"} for k, nm in enumerate(tools)] or [item]
    o = {"id": "resp_1", "object": "response", "created_at": 1, "status": "completed", "model": b["model"], "output": out, "error": None, "incomplete_details": None, "instructions": None, "metadata": {}, "parallel_tool_calls": True, "temperature": 1, "top_p": 1, "tool_choice": "auto", "tools": [],
         "usage": {"input_tokens": 5, "output_tokens": 7, "total_tokens": 12, "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}}}
    if not b.get("stream"): return JSONResponse(o)
    async def g():
        s = itertools.count()
        def ev(t, **k): return f"event: {t}\ndata: " + j({"type": t, "sequence_number": next(s), **k}) + "\n\n"
        yield ev("response.created", response={**o, "status": "in_progress", "output": []})
        yield ev("response.output_item.added", output_index=0, item={**item, "status": "in_progress", "content": []})
        yield ev("response.content_part.added", output_index=0, content_index=0, item_id="msg_1", part={"type": "output_text", "text": "", "annotations": []})
        for w in words(txt): yield ev("response.output_text.delta", output_index=0, content_index=0, item_id="msg_1", delta=w, logprobs=[])
        yield ev("response.output_text.done", output_index=0, content_index=0, item_id="msg_1", text=txt, logprobs=[])
        yield ev("response.output_item.done", output_index=0, item=item)
        yield ev("response.completed", response=o)
    return sse(g())

async def embeddings(req):
    b, u, res, st = await prep(req)
    inp = b["input"] if isinstance(b["input"], list) else [b["input"]]
    vec = [0.5, 0.25, 1.0]
    if b.get("encoding_format") == "base64":
        import base64, struct; vec = base64.b64encode(struct.pack("<3f", *vec)).decode()
    return JSONResponse({"object": "list", "model": b["model"], "data": [{"object": "embedding", "index": k, "embedding": vec} for k in range(len(inp))], "usage": {"prompt_tokens": 1, "total_tokens": 1}})

async def messages(req):
    b, u, res, st = await prep(req)
    if st: return JSONResponse({"type": "error", "error": {"type": "overloaded_error" if st == 529 else "fake_error", "message": f"fake {st}"}}, st, headers={"retry-after-ms": "20"})
    tools = pick_tools(b, u, res); txt = answer(u, res)
    blocks = [{"type": "tool_use", "id": f"toolu_{k}", "name": nm, "input": args_for(nm, u)} for k, nm in enumerate(tools)] or [{"type": "text", "text": txt}]
    stop = "tool_use" if tools else "end_turn"
    o = {"id": "msg_fake", "type": "message", "role": "assistant", "model": b["model"], "content": blocks, "stop_reason": stop, "stop_sequence": None, "usage": {"input_tokens": 5, "output_tokens": 7}}
    if not b.get("stream"): return JSONResponse(o)
    async def g():
        def ev(t, **k): return f"event: {t}\ndata: " + j({"type": t, **k}) + "\n\n"
        yield ev("message_start", message={**o, "content": [], "stop_reason": None, "usage": {"input_tokens": 5, "output_tokens": 1}})
        yield ev("ping")
        for k, bl in enumerate(blocks):
            if bl["type"] == "text":
                yield ev("content_block_start", index=k, content_block={"type": "text", "text": ""})
                for w in words(txt): yield ev("content_block_delta", index=k, delta={"type": "text_delta", "text": w}); await gap(u)
            else:
                yield ev("content_block_start", index=k, content_block={**bl, "input": {}})
                a = j(bl["input"])
                for p in (a[:4], a[4:]): yield ev("content_block_delta", index=k, delta={"type": "input_json_delta", "partial_json": p})
            yield ev("content_block_stop", index=k)
        yield ev("message_delta", delta={"stop_reason": stop, "stop_sequence": None}, usage={"output_tokens": 7})
        yield ev("message_stop")
    return sse(g())

app = Starlette(routes=[Route("/v1/chat/completions", chat, methods=["POST"]), Route("/v1/responses", responses, methods=["POST"]),
    Route("/v1/embeddings", embeddings, methods=["POST"]), Route("/v1/messages", messages, methods=["POST"])])
if __name__ == "__main__": uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="critical", backlog=2048)
