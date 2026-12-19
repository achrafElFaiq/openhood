"""Starts one copied backend. MODE: plain (openhood off), truth (openhood off + an independent recorder), openhood."""
import os, sys, json, threading, contextvars
name, mode, port = sys.argv[1], sys.argv[2], int(sys.argv[3])
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "apps", name); os.chdir(ROOT); sys.path[:] = [ROOT] + [p for p in sys.path if p != HERE]
if name == "gptr":                     # the token encoder is downloaded at first use: a local one instead
    import tiktoken
    class Enc:
        def encode(self, t, **k): return t.split()
        encode_ordinary = encode
        def decode(self, t): return " ".join(t)
    tiktoken.get_encoding = tiktoken.encoding_for_model = lambda *a, **k: Enc()
RID = contextvars.ContextVar("rid", default=None); LAST = [None]
def rid_now(): return RID.get() or (LAST[0] if name == "gptr" else None)      # a plain thread pool does not carry the context; that test sends one request at a time
if mode == "truth":
    M = sys.monitoring; T = 3; M.use_tool_id(T, "truth"); E = M.events
    out = open(os.environ["TRUTH"], "a", buffering=1); lock = threading.RLock(); ids = {}; n = [0]; PRE = ROOT + os.sep
    def mine(code): return code.co_filename.startswith(PRE) and not code.co_name.startswith("<") and code.co_flags & 1      # functions: not modules, class bodies, lambdas, comprehensions
    def put(**k):
        with lock: out.write(json.dumps(k) + "\n")
    def start(code, off):
        if not mine(code): return M.DISABLE
        rid = rid_now()
        if rid is None: return
        f = sys._getframe(1); b = f.f_back
        with lock: n[0] += 1; me = ids[id(f)] = n[0]
        direct = ids.get(id(b)) if b and mine(b.f_code) else None
        up, k = b, None
        while up and k is None: k = ids.get(id(up)) if mine(up.f_code) else None; up = up.f_back
        put(t="start", rid=rid, id=me, file=code.co_filename[len(PRE):], name=code.co_qualname.replace(".<locals>", ""), line=code.co_firstlineno, direct=direct, above=k)
        M.set_local_events(T, code, E.LINE)
    def line(code, ln):
        if mine(code) and rid_now() is not None: put(t="line", id=ids.get(id(sys._getframe(1))), line=ln)
    def ret(code, off, val):
        if mine(code) and rid_now() is not None: put(t="return", id=ids.get(id(sys._getframe(1))), type=type(val).__name__)
    def unwind(code, off, exc):
        if mine(code) and rid_now() is not None: put(t="unwind", id=ids.get(id(sys._getframe(1))), exc=type(exc).__name__, e=id(exc))
    def handled(code, off, exc):
        if mine(code) and rid_now() is not None: put(t="handled", id=ids.get(id(sys._getframe(1))), exc=type(exc).__name__, line=sys._getframe(1).f_lineno)
    for e, f in ((E.PY_START, start), (E.LINE, line), (E.PY_RETURN, ret), (E.PY_UNWIND, unwind), (E.EXCEPTION_HANDLED, handled)): M.register_callback(T, e, f)
    M.set_events(T, E.PY_START | E.PY_RETURN | E.PY_UNWIND | E.EXCEPTION_HANDLED)
if name == "compliance": from src.api.app import app
else: from backend.server.app import app
if mode == "openhood":
    import openhood; print("openhood from", os.path.realpath(openhood.__file__), flush=True)
class Tag:                            # the request's own number, for the recorder
    def __init__(self, app): self.app = app
    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"): LAST[0] = dict(scope["headers"]).get(b"x-rid", b"?").decode(); RID.set(LAST[0])
        await self.app(scope, receive, send)
import uvicorn
uvicorn.run(Tag(app) if mode == "truth" else app, host="127.0.0.1", port=port, log_level="warning")
