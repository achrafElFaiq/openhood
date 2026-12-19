import os
from fastapi import BackgroundTasks, FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from svc import raw_openai as oa, raw_anthropic as an, lc, graphs

app = FastAPI()
if os.environ.get("USE_OPENHOOD") == "1":
    from openhood import openhood
    openhood(app, port=int(os.environ["DASH_PORT"]))


class Ask(BaseModel):
    prompt: str


class Many(BaseModel):
    prompts: list[str]


class Answer(BaseModel):
    answer: str


def sse(gen):
    return StreamingResponse(gen, media_type="text/event-stream")


@app.post("/openai/chat")
def openai_chat(b: Ask) -> Answer: return Answer(answer=oa.ask(b.prompt))
@app.post("/openai/achat")
async def openai_achat(b: Ask) -> Answer: return Answer(answer=await oa.aask(b.prompt))
@app.post("/openai/stream")
async def openai_stream(b: Ask): return sse(oa.astream(b.prompt))
@app.post("/openai/stream-sync")
def openai_stream_sync(b: Ask): return sse(oa.stream_sync(b.prompt))
@app.post("/openai/tools")
async def openai_tools(b: Ask) -> Answer: return Answer(answer=await oa.tool_loop(b.prompt))
@app.post("/openai/stream-tools")
async def openai_stream_tools(b: Ask): return sse(oa.stream_tool_loop(b.prompt))
@app.post("/openai/parse")
async def openai_parse(b: Ask) -> oa.Verdict: return await oa.parse(b.prompt)
@app.post("/openai/responses")
async def openai_responses(b: Ask) -> Answer: return Answer(answer=await oa.respond(b.prompt))
@app.post("/openai/responses-stream")
async def openai_responses_stream(b: Ask) -> Answer: return Answer(answer=await oa.respond_stream(b.prompt))
@app.post("/openai/embed")
async def openai_embed(b: Ask) -> list[float]: return await oa.embed(b.prompt)
@app.post("/openai/guarded")
async def openai_guarded(b: Ask) -> Answer: return Answer(answer=await oa.guarded(b.prompt))
@app.post("/openai/gather")
async def openai_gather(b: Many) -> list[str]: return await oa.gather(b.prompts)
@app.post("/openai/pool")
def openai_pool(b: Many) -> list[str]: return oa.pool(b.prompts)
@app.post("/openai/to-thread")
async def openai_to_thread(b: Ask) -> Answer: return Answer(answer=await oa.to_thread(b.prompt))
@app.post("/openai/raw-bytes")
async def openai_raw_bytes(b: Ask) -> int: return await oa.raw_bytes(b.prompt)
@app.post("/openai/fresh")
async def openai_fresh(b: Ask) -> Answer: return Answer(answer=await oa.fresh_client(b.prompt))


@app.post("/openai/background")
async def openai_background(b: Ask, bg: BackgroundTasks) -> Answer:
    bg.add_task(oa.aask, b.prompt)
    return Answer(answer="queued")


@app.post("/anthropic/chat")
def anthropic_chat(b: Ask) -> Answer: return Answer(answer=an.claude(b.prompt))
@app.post("/anthropic/achat")
async def anthropic_achat(b: Ask) -> Answer: return Answer(answer=await an.aclaude(b.prompt))
@app.post("/anthropic/stream")
async def anthropic_stream(b: Ask): return sse(an.claude_stream(b.prompt))
@app.post("/anthropic/tools")
async def anthropic_tools(b: Ask) -> Answer: return Answer(answer=await an.claude_tools(b.prompt))
@app.post("/anthropic/guarded")
async def anthropic_guarded(b: Ask) -> Answer: return Answer(answer=await an.claude_guarded(b.prompt))


@app.post("/lc/chat")
async def lc_chat(b: Ask) -> Answer: return Answer(answer=await lc.lc_chat(b.prompt))
@app.post("/lc/sync")
def lc_sync(b: Ask) -> Answer: return Answer(answer=lc.lc_sync(b.prompt))
@app.post("/lc/stream")
async def lc_stream(b: Ask): return sse(lc.lc_stream(b.prompt))
@app.post("/lc/tokens")
async def lc_tokens(b: Ask): return sse(lc.lc_tokens(b.prompt))
@app.post("/lc/batch")
def lc_batch(b: Many) -> list[str]: return lc.lc_batch(b.prompts)
@app.post("/lc/abatch")
async def lc_abatch(b: Many) -> list[str]: return await lc.lc_abatch(b.prompts)
@app.post("/lc/agent")
async def lc_agent(b: Ask, who: str = "openai") -> Answer: return Answer(answer=await lc.lc_agent(b.prompt, who))
@app.post("/lc/structured")
async def lc_structured(b: Ask) -> oa.Verdict: return await lc.lc_structured(b.prompt)


@app.post("/graph/run")
async def graph_run(b: Ask) -> Answer: return Answer(answer=await graphs.run_graph(b.prompt))
@app.post("/graph/sync")
def graph_sync(b: Ask) -> Answer: return Answer(answer=graphs.run_sync_graph(b.prompt))
@app.post("/graph/tokens")
async def graph_tokens(b: Ask): return sse(graphs.graph_tokens(b.prompt))
@app.post("/graph/human/{thread}")
async def human_start(thread: str, b: Ask) -> Answer: return Answer(answer=await graphs.start_human(thread, b.prompt))
@app.post("/graph/human/{thread}/resume")
async def human_resume(thread: str, ok: bool) -> Answer: return Answer(answer=await graphs.resume_human(thread, ok))
