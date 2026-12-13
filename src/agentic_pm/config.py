from functools import lru_cache
from urllib.parse import quote

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_provider: str = "groq"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "qwen3:4b"

    embedding_model: str = "bge-m3"
    embedding_dim: int = 1024

    postgres_user: str = "agentic"
    postgres_password: str = ""
    postgres_db: str = "agentic_pm"
    postgres_host: str = "postgres"
    postgres_port: int = 5432

    max_upload_mb: int = 10
    chat_history_messages: int = 10
    retrieval_k: int = 4

    jwt_secret: str = ""
    jwt_expire_minutes: int = 480

    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "http://langfuse:3000"

    @property
    def database_url(self) -> str:
        user = quote(self.postgres_user, safe="")
        password = quote(self.postgres_password, safe="")
        host = f"{self.postgres_host}:{self.postgres_port}"
        return f"postgresql://{user}:{password}@{host}/{self.postgres_db}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
