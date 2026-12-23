from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    openai_api_key: str = "test-key"
    anthropic_api_key: str = "test-key"
    draft_model: str = "gpt-4o-mini"
    summary_model: str = "claude-sonnet-4-5"


settings = Settings()
