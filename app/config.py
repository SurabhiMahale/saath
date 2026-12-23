"""Settings for SAATH, read from environment variables and the .env file."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # env_ignore_empty: a blank line like "GEMINI_API_KEY=" counts as no key.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    gemini_api_key: SecretStr | None = None  # hidden when printed
    # Gemini's OpenAI-compatible address, so the openai library works unchanged.
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    model_primary: str = "gemini-3.5-flash-lite"  # gemini-3.8-flash was overloaded in every test
    model_fast: str = "gemini-3.5-flash-lite"
    model_backups: list[str] = ["gemini-3.1-flash-lite", "gemini-3.8-flash"]  # tried in order
    model_embedding: str = "gemini-embedding-001"
    embedding_size: int = 768
    llm_timeout_seconds: float = 15.0  # for each model tried
    llm_slow_seconds: float = 3.0  # if there is no answer by now, ask the next model as well
    llm_rest_seconds: float = 120.0  # how long to skip a model that hung or was over its limit
    llm_busy_rest_seconds: float = 20.0  # and one that was overloaded, which usually passes sooner
    llm_pause_seconds: float = 1.0  # before going round the models again
    llm_total_seconds: float = 30.0  # don't start another try after this long
    llm_max_retries: int = 2
    daily_ai_dollars: float = 0.50  # at paid prices, for each running copy of the API. Then offline plans only
    trace_file: str = "logs/traces.jsonl"  # "-" prints traces, "off" saves none. On Vercel they are always printed.


@lru_cache  # read the settings once, reuse everywhere
def get_settings() -> Settings:
    return Settings()
