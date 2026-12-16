from functools import cached_property

import httpx
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from contracts.config import Settings
from contracts.integrations.documents import DocumentStore
from contracts.integrations.notifier import Notifier
from contracts.integrations.registry import CompanyRegistry
from contracts.llm.gateway import LLMGateway
from contracts.llm.providers import AnthropicProvider, LiteLLMProvider, OpenAIProvider
from contracts.review.flow import ReviewFlow


class Container:
    def __init__(self, settings: Settings):
        self.settings = settings

    @cached_property
    def redis(self) -> Redis:
        return Redis.from_url(self.settings.redis_url, decode_responses=True)

    @cached_property
    def sessions(self) -> async_sessionmaker:
        return async_sessionmaker(create_async_engine(self.settings.database_url), expire_on_commit=False)

    @cached_property
    def http(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=10)

    @cached_property
    def documents(self) -> DocumentStore:
        return DocumentStore(self.settings.s3, self.settings.bucket)

    @cached_property
    def gateway(self) -> LLMGateway:
        return LLMGateway(
            OpenAIProvider(self.settings.openai),
            [AnthropicProvider(self.settings.anthropic), LiteLLMProvider("mistral/mistral-small-latest")],
        )

    @cached_property
    def flow(self) -> ReviewFlow:
        return ReviewFlow(self.gateway, self.documents, CompanyRegistry(self.http, self.settings.registry_url))

    def notifier(self) -> Notifier:
        return Notifier(self.http)
