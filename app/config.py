from pydantic import ValidationError
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    NEBIUS_API_KEY: str
    GITHUB_TOKEN: str | None = None
    LLM_MODEL: str = "Qwen/Qwen3-235B-A22B-Instruct-2507"
    NEBIUS_BASE_URL: str = "https://api.studio.nebius.com/v1/"
    MAX_CONTEXT_TOKENS: int = 100_000
    MAX_FILE_SIZE_BYTES: int = 100_000
    MAX_FILES_TO_FETCH: int = 40

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


try:
    settings = Settings()  # type: ignore[call-arg]
except ValidationError as exc:
    raise RuntimeError(
        "NEBIUS_API_KEY is not set. "
        "Create a .env file (see .env.example) or export NEBIUS_API_KEY."
    ) from exc
