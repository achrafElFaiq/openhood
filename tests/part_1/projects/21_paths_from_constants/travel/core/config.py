from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TRAVEL_")

    project_name: str = "Travel"
    api_root: str = "/api"
    api_version: int = 2
    partner_prefix: str = "/partners"
    health_path: str = "/healthz"
    flights_url: str = "https://flights.test"


settings = Settings()
