"""Local stand-in for every outside service: LLM, embeddings, web search, web pages, Langfuse. Logs each request it gets."""
import base64, hashlib, json, re, struct, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
PORT, LOG = int(sys.argv[1]), open(sys.argv[2], "a", buffering=1)
LOCK = threading.Lock(); DELAY = float(sys.argv[3]) if len(sys.argv) > 3 else 0.03

def vec(text):
    v = [0.0] * 1536
    for w in re.findall(r"\w+", text.lower()): v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 1536] += 1.0
    v[0] += 0.01; return v

def llm(msgs, tools):
    text = lambda m: m["content"] if isinstance(m.get("content"), str) else json.dumps(m.get("content"))
    sys_ = "\n".join(text(m) for m in msgs if m["role"] == "system"); user = next((text(m) for m in reversed(msgs) if m["role"] == "user"), ""); every = sys_ + user
    if "PANNE" in user: return None
    if "Classifiez l'intention" in sys_:
        u = user.lower(); return "chitchat" if "bonjour" in u else "followup" if "précise" in u else "research"
    if '"relevant" et "excerpts"' in sys_:
        q, _, art = user.partition("Article (")
        return json.dumps({"relevant": "hors sujet" not in q, "excerpts": [] if "hors sujet" in q else [art.split("\n", 1)[1][:60]]}, ensure_ascii=False)
    if '"finding"' in sys_: return json.dumps({"finding": "Conclusion pour " + re.search(r"Article: (.*)", user).group(1)}, ensure_ascii=False)
    if "Extrayez chaque affirmation" in sys_: return user
    if "OUI ou NON" in sys_: return "NON" if "INVENTE" in user.split("Conclusions:")[0] else "OUI"
    if "Generate the compliance report" in user: return "Rapport de synthèse."
    if "Conclusions:\n" in user: return "Première affirmation.\n" + ("Affirmation INVENTE." if "fabule" in user and "Corrigez les points" not in user else "Deuxième affirmation.")
    if "naturelle et concise" in sys_: return "Bonjour, comment puis-je aider ?"
    # gpt-researcher
    if user.startswith("task: "): return json.dumps({"server": "Test Agent", "agent_role_prompt": "You are a test agent."})
    if "search queries" in every: return json.dumps(["first sub question", "second sub question"])
    if tools and "search the web" in user and not any(m["role"] == "tool" for m in msgs): return {"tool": tools[0]["function"]["name"], "args": {"query": "latest figures"}}
    if any(m["role"] == "tool" for m in msgs): return "Answer built on the search results."
    return "# Report\n\nA short paragraph about the subject.\n\n## Findings\n\n- one finding\n- another finding\n"

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def out(self, code, body, kind="application/json", log=None):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        with LOCK: LOG.write(json.dumps({"at": time.time(), "method": self.command, "path": self.path, "status": code, "request": log, "auth": self.headers.get("authorization"), "sent": len(raw)}) + "\n")
        self.send_response(code); self.send_header("content-type", kind); self.send_header("content-length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_GET(self):
        if self.path.startswith("/page/"):
            n = self.path.split("/")[-1]; time.sleep(DELAY)
            return self.out(200, (f"<html><head><title>Page {n}</title></head><body><article>" + "".join(f"<p>Paragraph {i} of page {n}: the first sub question and the second sub question are about latest figures and solar energy storage facts number {i}.</p>" for i in range(12)) + "</article></body></html>").encode(), "text/html; charset=utf-8", "page")
        self.out(200, {})
    def do_POST(self):
        if "chunked" in (self.headers.get("transfer-encoding") or ""):
            raw = b""
            while (n := int(self.rfile.readline().strip() or b"0", 16)): raw += self.rfile.read(n); self.rfile.readline()
            self.rfile.readline()
        else: raw = self.rfile.read(int(self.headers.get("content-length") or 0))
        if "/api/public" in self.path: return self.out(200, b"{}", log="langfuse")
        req = json.loads(raw or b"{}")
        if self.path.endswith("/embeddings"):
            time.sleep(DELAY); inp = req["input"] if isinstance(req["input"], list) else [req["input"]]
            enc = (lambda v: base64.b64encode(struct.pack("<1536f", *v)).decode()) if req.get("encoding_format") == "base64" else (lambda v: v)
            return self.out(200, {"object": "list", "model": req["model"], "data": [{"object": "embedding", "index": i, "embedding": enc(vec(t))} for i, t in enumerate(inp)], "usage": {"prompt_tokens": 1, "total_tokens": 1}}, log={"embed": inp})
        if self.path.startswith("/tavily"):
            time.sleep(DELAY); q = req["query"]; k = int(hashlib.md5(q.encode()).hexdigest(), 16) % 3
            return self.out(200, {"query": q, "results": [{"title": f"Page {n}", "url": f"http://127.0.0.1:{PORT}/page/{n}", "content": f"snippet {n}", "score": 0.9} for n in (k + 1, k + 2)]}, log={"search": q})
        time.sleep(DELAY); msgs = req["messages"]; a = llm(msgs, req.get("tools"))
        log = {"chat": [m["role"] for m in msgs], "system": str(msgs[0].get("content"))[:60], "user": str(msgs[-1].get("content"))[:300], "stream": bool(req.get("stream"))}
        if a is None: return self.out(500, {"error": {"message": "the stand-in is down", "type": "server_error"}}, log=log)
        base = {"id": "chatcmpl-1", "created": 1, "model": req["model"]}; use = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        msg = {"role": "assistant", "content": a} if isinstance(a, str) else {"role": "assistant", "content": None, "tool_calls": [{"id": "call_1", "type": "function", "function": {"name": a["tool"], "arguments": json.dumps(a["args"])}}]}
        if not req.get("stream"): return self.out(200, {**base, "object": "chat.completion", "choices": [{"index": 0, "message": msg, "finish_reason": "stop" if isinstance(a, str) else "tool_calls"}], "usage": use}, log=log)
        ev = [{"choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": None}]}] + [{"choices": [{"index": 0, "delta": {"content": w}, "finish_reason": None}]} for w in re.findall(r"\S+\s*|\s+", a)] + [{"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}, {"choices": [], "usage": use}]
        self.out(200, "".join("data: " + json.dumps({**base, "object": "chat.completion.chunk", **e}) + "\n\n" for e in ev).encode() + b"data: [DONE]\n\n", "text/event-stream", log=log)
class S(ThreadingHTTPServer): daemon_threads = True; request_queue_size = 128
S(("127.0.0.1", PORT), H).serve_forever()
