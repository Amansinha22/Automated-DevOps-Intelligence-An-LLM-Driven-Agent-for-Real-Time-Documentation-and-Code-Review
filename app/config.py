from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://devops:devops@localhost:5432/devops_intelligence"
    github_webhook_secret: str = ""
    github_token: str = ""
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    publish_github_reviews: bool = False
    max_changed_files: int = 20
    max_patch_chars: int = 30000
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
