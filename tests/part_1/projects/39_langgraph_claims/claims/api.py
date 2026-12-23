from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse, Response, StreamingResponse
from pydantic import BaseModel

from claims.assistant import ask
from claims.graph import graph

app = FastAPI(title="Claims triage")


class NewClaim(BaseModel):
    number: str
    policy: str
    text: str


class Question(BaseModel):
    text: str


def thread(number: str) -> dict:
    return {"configurable": {"thread_id": number}}


@app.post("/claims")
async def submit_claim(claim: NewClaim):
    state = await graph.ainvoke(
        {"policy_number": claim.policy, "text": claim.text}, config=thread(claim.number)
    )
    return {"decision": state["decision"], "letter": state.get("letter")}


@app.post("/claims/stream")
async def submit_claim_stream(claim: NewClaim):
    async def steps():
        async for update in graph.astream(
            {"policy_number": claim.policy, "text": claim.text},
            config=thread(claim.number),
            stream_mode="updates",
        ):
            yield ",".join(update) + "\n"

    return StreamingResponse(steps(), media_type="text/plain")


@app.get("/claims/{number}")
async def read_claim(number: str):
    snapshot = await graph.aget_state(thread(number))
    if not snapshot.values:
        raise HTTPException(404, "unknown claim")
    return {"decision": snapshot.values.get("decision")}


@app.get("/graph.mmd", response_class=PlainTextResponse)
def graph_source():
    return graph.get_graph().draw_mermaid()


@app.get("/graph.png")
def graph_image():
    return Response(graph.get_graph().draw_mermaid_png(), media_type="image/png")


@app.post("/questions")
def answer_question(question: Question):
    return {"answer": ask(question.text)}
