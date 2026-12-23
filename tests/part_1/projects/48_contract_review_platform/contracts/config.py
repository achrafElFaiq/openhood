from functools import cached_property, lru_cache

import boto3
from anthropic import AsyncAnthropic
from openai import AsyncOpenAI
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CONTRACTS_")

    database_url: str = "postgresql+asyncpg://contracts:test@db.test/contracts"
    redis_url: str = "redis://redis.test:6379/1"
    bucket: str = "contracts"
    registry_url: str = "http://registry.test"
    openai_api_key: str = "test-key"
    anthropic_api_key: str = "test-key"

    @cached_property
    def openai(self) -> AsyncOpenAI:
        return AsyncOpenAI(api_key=self.openai_api_key, max_retries=0)

    @cached_property
    def anthropic(self) -> AsyncAnthropic:
        return AsyncAnthropic(api_key=self.anthropic_api_key, max_retries=0)

    @cached_property
    def s3(self):
        return boto3.client("s3", region_name="eu-west-1", aws_access_key_id="test", aws_secret_access_key="test")


@lru_cache
def get_settings() -> Settings:
    return Settings()
