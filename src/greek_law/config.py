from typing import Literal

from pydantic import PostgresDsn, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
    )

    app_env: Literal["local", "ci", "prod"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "ilsp/llama-krikri-8b-instruct"
    request_timeout: float = 30
    database_url: PostgresDsn = PostgresDsn(
        "postgresql://greek_law:greek_law@localhost:5432/greek_law"
    )
    judge_base_url: str = "http://localhost:8000/v1"  # oLMX server
    # JUDGE_BASE_URL=http://localhost:11435/v1 # Ollama Server
    judge_model: str = "Qwen4-35B-A3B-oQ4e-mtp"
    # JUDGE_MODEL=qwen3:30b
    judge_api_key: SecretStr | None = None
