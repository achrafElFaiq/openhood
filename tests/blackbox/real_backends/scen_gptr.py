from lib import *
U = b"--BND\r\ncontent-disposition: form-data; name=\"file\"; filename=\"notes.txt\"\r\ncontent-type: text/plain\r\n\r\nsolar energy storage notes\r\n--BND--\r\n"
REP = {"task": "solar energy storage", "report_type": "research_report", "report_source": "web", "tone": "Objective", "repo_name": "r", "branch_name": "b", "generate_in_background": False}
MSG = lambda t: {"report": "Solar panels store energy in batteries.", "messages": [{"role": "user", "content": t}]}
SCEN = [("home", "GET", "/", None), ("discovery", "GET", "/.well-known/agent-discovery.json", None), ("list", "GET", "/api/reports", None),
 ("create", "POST", "/api/reports", {"id": "r1", "question": "Q?", "answer": "Solar panels store energy.", "timestamp": 1}), ("get", "GET", "/api/reports/r1", None), ("list-ids", "GET", "/api/reports?report_ids=r1,zz", None),
 ("update", "PUT", "/api/reports/r1", {"question": "Q2?"}), ("chat-r1", "POST", "/api/reports/r1/chat", {"role": "user", "content": "what about batteries?"}), ("chatlog", "GET", "/api/reports/r1/chat", None),
 ("bad-json", "POST", "/api/reports", b"{nope"), ("delete", "DELETE", "/api/reports/r1", None), ("gone", "GET", "/api/reports/r1", None), ("docx", "GET", "/report/none", None),
 ("chat", "POST", "/api/chat", MSG("hello there")), ("chat-tool", "POST", "/api/chat", MSG("please search the web")), ("chat-refused", "POST", "/api/chat", {"report": 3}),
 ("upload", "POST", "/upload/", U), ("files", "GET", "/files/", None), ("rmfile", "DELETE", "/files/notes.txt", None), ("rmfile2", "DELETE", "/files/notes.txt", None), ("multi", "POST", "/api/multi_agents", None),
 ("report", "POST", "/report/", REP), ("report-bg", "POST", "/report/", {**REP, "task": "wind power", "generate_in_background": True}), ("static", "GET", "/static/nothing.css", None)]
def env(stub_port, d, mode):
    docs = os.path.join(d, "docs-" + mode); os.makedirs(docs, exist_ok=True)
    return {"OPENAI_BASE_URL": f"http://127.0.0.1:{stub_port}/v1", "OPENAI_API_KEY": "sk-proj-madeupAAAA1111BBBB2222CCCC3333DDDD4444", "TAVILY_API_KEY": "tvly-madeup-000111222333", "STUB_TAVILY": f"http://127.0.0.1:{stub_port}/tavily",
        "RETRIEVER": "tavily", "ALLOW_PRIVATE_URLS": "true", "DOC_PATH": docs, "REPORT_STORE_PATH": os.path.join(d, f"reports-{mode}.json"), "LANGCHAIN_TRACING_V2": "false", "FAST_LLM": "openai:gpt-4o-mini", "SMART_LLM": "openai:gpt-4o", "STRATEGIC_LLM": "openai:gpt-4o"}
def play(port, log, scen=SCEN, quiet=4):
    ans, got = {}, {}
    for rid, m, path, body in scen:
        a = len(read(log)); h = {"x-rid": rid, **({"content-type": "multipart/form-data; boundary=BND"} if rid == "upload" else {})}
        ans[rid] = http(port, m, path, body, h, timeout=90)
        if rid == "report-bg":                        # its work goes on after the answer: until the stand-ins are quiet
            n, k = -1, 0
            while k < quiet: time.sleep(.5); m2 = len(read(log)); k = k + 1 if m2 == n else 0; n = m2
        got[rid] = read(log)[a:]
    return ans, got
