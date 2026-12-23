from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from contracts.dependencies import ContainerDep, Contracts, require_client
from contracts.integrations.answer_cache import AnswerCache

router = APIRouter(prefix="/contracts/{contract_id}/questions", dependencies=[Depends(require_client)])


class Question(BaseModel):
    text: str


async def build_prompt(contract_id: str, question: Question, contracts: Contracts, container: ContainerDep) -> str:
    contract = await contracts.get(contract_id)
    if contract is None:
        raise HTTPException(404)
    text = await container.documents.text(contract.document)
    return f"Contract:\n{text}\n\nQuestion: {question.text}"


def answer_cache(container: ContainerDep) -> AnswerCache:
    return AnswerCache(container.redis)


@router.post("")
async def ask(
    contract_id: str,
    question: Question,
    container: ContainerDep,
    prompt: str = Depends(build_prompt),
    cache: AnswerCache = Depends(answer_cache),
):
    if stored := await cache.get(contract_id, question.text):
        return {"answer": stored, "cached": True}
    answer = await container.gateway.complete(prompt)
    await cache.put(contract_id, question.text, answer)
    return {"answer": answer, "cached": False}


@router.post("/stream")
async def ask_stream(container: ContainerDep, prompt: str = Depends(build_prompt)):
    return StreamingResponse(container.gateway.stream(prompt), media_type="text/plain")
