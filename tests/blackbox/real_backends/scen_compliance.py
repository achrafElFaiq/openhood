from lib import *
Q = "Quelles obligations pour un livre blanc de crypto-actifs ?"
SCEN = [  # id, method, path, body
 ("health", "GET", "/health", None), ("ready", "GET", "/health/ready", None), ("stats", "GET", "/ingestion/stats", None),
 ("chitchat", "POST", "/chat", {"input_text": "Bonjour", "thread_id": "t1"}),
 ("research", "POST", "/chat", {"input_text": Q, "thread_id": "t2"}),
 ("followup", "POST", "/chat", {"input_text": "précise ta réponse", "thread_id": "t2"}),
 ("synthesis", "POST", "/chat", {"input_text": "Generate synthesis", "thread_id": "t2"}),
 ("critic", "POST", "/chat", {"input_text": Q + " fabule", "thread_id": "t3"}),
 ("fallback", "POST", "/chat", {"input_text": Q + " hors sujet", "thread_id": "t4"}),
 ("refused", "POST", "/chat", {"thread_id": "t5"}),
 ("stream", "POST", "/chat/stream", {"input_text": Q, "thread_id": "t6"}),
 ("llm-down", "POST", "/chat", {"input_text": "PANNE", "thread_id": "t7"}),
 ("stream-down", "POST", "/chat/stream", {"input_text": "PANNE", "thread_id": "t8"}),
 ("no-route", "GET", "/nope", None)]
def env(stub_port, pg_port): return {"STUB_LLM": f"http://127.0.0.1:{stub_port}/v1", "OPENROUTER_API_KEY": "sk-or-v1-madeup0123456789abcdef0123456789abcdef0123456789abcdef", "DATABASE_URL": f"postgresql://tester:madeup-db-pass@127.0.0.1:{pg_port}/compliance_db",
    "LANGFUSE_PUBLIC_KEY": "pk-lf-madeup-0001", "LANGFUSE_SECRET_KEY": "sk-lf-madeup-0002", "LANGFUSE_BASE_URL": f"http://127.0.0.1:{stub_port}", "LANGFUSE_HOST": f"http://127.0.0.1:{stub_port}", "LANGGRAPH_ALLOWED_MSGPACK_MODULES": "src.domain.models.models"}
def database(port, d):
    p = postgres(port, d)
    import subprocess
    subprocess.run([PG + "/createdb", "-h", "127.0.0.1", "-p", str(port), "-U", "tester", "compliance_db"], check=True, env=BASE)
    subprocess.run([PY["compliance"], "-B", os.path.join(HERE, "seed.py"), f"postgresql://tester@127.0.0.1:{port}/compliance_db", os.path.join(HERE, "apps/compliance/db/init.sql")], check=True, env=BASE); return p
def play(port, log, scen=SCEN):
    """sends every request one after the other; returns the answers and what the outside services got for each"""
    ans, got = {}, {}
    for rid, m, path, body in scen:
        a = len(read(log))
        try: ans[rid] = http(port, m, path, body, {"x-rid": rid})
        except Exception as e: ans[rid] = (None, type(e).__name__)
        time.sleep(.15); got[rid] = [x for x in read(log)[a:] if x["request"] != "langfuse"]
    return ans, got
