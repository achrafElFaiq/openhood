from fastapi import APIRouter, Depends

from helpdesk.api.deps import get_log
from helpdesk.history import ConversationLog

router = APIRouter(prefix="/history", tags=["history"])


@router.get("/{conversation_id}")
async def read_history(conversation_id: str, log: ConversationLog = Depends(get_log)):
    return log.get(conversation_id)


@router.delete("/{conversation_id}", status_code=204)
async def clear_history(conversation_id: str, log: ConversationLog = Depends(get_log)):
    log.delete(conversation_id)
