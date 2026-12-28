from fastapi import APIRouter, Depends
from pydantic import BaseModel

from helpdesk.api.deps import get_assistant, get_log
from helpdesk.assistant import Assistant
from helpdesk.history import ConversationLog

router = APIRouter(prefix="/chat", tags=["chat"])


class Question(BaseModel):
    text: str


@router.post("/{conversation_id}")
async def ask(
    conversation_id: str,
    question: Question,
    assistant: Assistant = Depends(get_assistant),
    log: ConversationLog = Depends(get_log),
):
    reply = await assistant.answer(log.get(conversation_id), question.text)
    log.append(conversation_id, question.text, reply)
    return {"reply": reply}
