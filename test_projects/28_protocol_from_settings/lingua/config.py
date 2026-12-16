from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LINGUA_")

    engine: Literal["deepl", "openai", "glossary"] = "glossary"
    store: Literal["s3", "memory"] = "memory"
    deepl_key: str = "test-key"
    openai_key: str = "test-key"
    bucket: str = "translations"


@lru_cache
def get_settings() -> Settings:
    return Settings()
