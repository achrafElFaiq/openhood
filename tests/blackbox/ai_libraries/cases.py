"""What each route must do, written from reading proj/ (not from openhood).
(path, body, functions that run {name: times}, functions whose own line reaches a model {name: (port, calls of it, line runs)}, HTTP requests the model servers get)"""
W = lambda n: f"say {n}"
def cases(m):
    """m: a unique mark put in every prompt"""
    p = lambda s="": {"prompt": f"{m} {s}".strip()}
    many = {"prompts": [f"{m} p{i}" for i in range(4)]}
    O, A = "oa", "an"
    tools = {"run_tool": 2, "get_weather": 1, "add": 1}
    return [
     ("/openai/chat", p(), {"openai_chat": 1, "ask": 1}, {"ask": (O, 1, 1)}, 1),
     ("/openai/achat", p(), {"openai_achat": 1, "aask": 1}, {"aask": (O, 1, 1)}, 1),
     ("/openai/stream", p("a b c"), {"openai_stream": 1, "sse": 1, "astream": 1}, {"astream": (O, 1, 1)}, 1),
     ("/openai/stream-sync", p("a b c"), {"openai_stream_sync": 1, "sse": 1, "stream_sync": 1}, {"stream_sync": (O, 1, 1)}, 1),
     ("/openai/tools", p("[tools]"), {"openai_tools": 1, "tool_loop": 1, **tools}, {"tool_loop": (O, 1, 2)}, 2),
     ("/openai/stream-tools", p("[tools]"), {"openai_stream_tools": 1, "sse": 1, "stream_tool_loop": 1, **tools}, {"stream_tool_loop": (O, 1, 2)}, 2),
     ("/openai/parse", p(), {"openai_parse": 1, "parse": 1}, {"parse": (O, 1, 1)}, 1),
     ("/openai/responses", p(), {"openai_responses": 1, "respond": 1}, {"respond": (O, 1, 1)}, 1),
     ("/openai/responses-stream", p(), {"openai_responses_stream": 1, "respond_stream": 1}, {"respond_stream": (O, 1, 1)}, 1),
     ("/openai/embed", p(), {"openai_embed": 1, "embed": 1}, {"embed": (O, 1, 1)}, 1),
     ("/openai/guarded", p("[status=401]"), {"openai_guarded": 1, "guarded": 1, "aask": 1}, {"aask": (O, 1, 1)}, 1),
     ("/openai/gather", many, {"openai_gather": 1, "gather": 1, "aask": 4}, {"aask": (O, 4, 4)}, 4),
     ("/openai/pool", many, {"openai_pool": 1, "pool": 1, "ask": 4}, {"ask": (O, 4, 4)}, 4),
     ("/openai/to-thread", p(), {"openai_to_thread": 1, "to_thread": 1, "ask": 1}, {"ask": (O, 1, 1)}, 1),
     ("/openai/raw-bytes", p(), {"openai_raw_bytes": 1, "raw_bytes": 1}, {"raw_bytes": (O, 1, 1)}, 1),
     ("/openai/fresh", p(), {"openai_fresh": 1, "fresh_client": 1}, {"fresh_client": (O, 1, 1)}, 1),
     ("/openai/background", p(), {"openai_background": 1, "aask": 1}, {"aask": (O, 1, 1)}, 1),
     ("/anthropic/chat", p(), {"anthropic_chat": 1, "claude": 1}, {"claude": (A, 1, 1)}, 1),
     ("/anthropic/achat", p(), {"anthropic_achat": 1, "aclaude": 1}, {"aclaude": (A, 1, 1)}, 1),
     ("/anthropic/stream", p("a b c"), {"anthropic_stream": 1, "sse": 1, "claude_stream": 1}, {"claude_stream": (A, 1, 1)}, 1),
     ("/anthropic/tools", p("[tools]"), {"anthropic_tools": 1, "claude_tools": 1, "use_tool": 2, "get_weather": 1, "add": 1}, {"claude_tools": (A, 1, 2)}, 2),
     ("/anthropic/guarded", p("[status=400]"), {"anthropic_guarded": 1, "claude_guarded": 1, "aclaude": 1}, {"aclaude": (A, 1, 1)}, 1),
     ("/lc/chat", p(), {"lc_chat": 2}, {"lc_chat": (O, 1, 1)}, 1),
     ("/lc/sync", p(), {"lc_sync": 2}, {"lc_sync": (A, 1, 1)}, 1),
     ("/lc/stream", p("a b c"), {"lc_stream": 2, "sse": 1, "shout": 1}, {"lc_stream": (O, 1, 1)}, 1),
     ("/lc/tokens", p("a b c"), {"lc_tokens": 2, "sse": 1}, {"lc_tokens": (O, 1, 1)}, 1),
     ("/lc/batch", many, {"lc_batch": 2, "shout": 4}, {"lc_batch": (O, 1, None)}, 4),
     ("/lc/abatch", many, {"lc_abatch": 2, "shout": 4}, {"lc_abatch": (O, 1, None)}, 4),
     ("/lc/agent", p("[tools]"), {"lc_agent": 2, "lookup_weather": 1, "add_numbers": 1}, {"lc_agent": (O, 1, None)}, 2),
     ("/lc/agent?who=claude", p("[tools]"), {"lc_agent": 2, "lookup_weather": 1, "add_numbers": 1}, {"lc_agent": (A, 1, None)}, 2),
     ("/lc/structured", p(), {"lc_structured": 2}, {"lc_structured": (O, 1, 1)}, 1),
     ("/graph/run", p("one"), {"graph_run": 1, "run_graph": 1, "classify": 1, "route": 1, "single": 1, "aclaude": 1, "finish": 1}, {"aclaude": (A, 1, 1)}, 1),
     ("/graph/run", p("split"), {"graph_run": 1, "run_graph": 1, "classify": 1, "route": 1, "worker": 3, "aask": 3, "finish": 1}, {"aask": (O, 3, 3)}, 3),
     ("/graph/sync", p(), {"graph_sync": 1, "run_sync_graph": 1, "sync_a": 1, "sync_b": 1, "ask": 2, "finish": 1}, {"ask": (O, 2, 2)}, 2),
     ("/graph/tokens", p("a b c"), {"graph_tokens": 2, "sse": 1, "talk": 1}, {"talk": (O, 1, 1)}, 1),
     (f"/graph/human/{m}", p(), {"human_start": 1, "start_human": 1, "talk": 1, "review": 1}, {"talk": (O, 1, 1)}, 1),
     (f"/graph/human/{m}/resume?ok=true", None, {"human_resume": 1, "resume_human": 1, "review": 1}, {}, 0),
    ]
