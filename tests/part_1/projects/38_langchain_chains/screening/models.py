import os

from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI

OPENAI_KEY = os.getenv("OPENAI_API_KEY", "test-key")
ANTHROPIC_KEY = os.getenv("ANTHROPIC_API_KEY", "test-key")

fast = ChatOpenAI(model="gpt-4o-mini", temperature=0, api_key=OPENAI_KEY)


def careful_model() -> ChatAnthropic:
    return ChatAnthropic(model="claude-sonnet-4-5", api_key=ANTHROPIC_KEY, max_tokens=800)


def chat_model() -> ChatOpenAI:
    return fast
