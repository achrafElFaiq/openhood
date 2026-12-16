from fastapi import Request

from helpdesk.assistant import Assistant
from helpdesk.history import ConversationLog


def get_assistant(request: Request) -> Assistant:
    return request.app.state.assistant


def get_log(request: Request) -> ConversationLog:
    return request.app.state.log
