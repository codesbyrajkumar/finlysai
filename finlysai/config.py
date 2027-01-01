from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RUNTIME_DIR = DATA_DIR / "runtime"
MODEL_DIR = DATA_DIR / "models" / "minilm"
DUCKDB_PATH = RUNTIME_DIR / "mindbank.duckdb"
SQLITE_PATH = RUNTIME_DIR / "finlysai.sqlite"
CHECKPOINT_PATH = RUNTIME_DIR / "checkpoints.sqlite"
CHROMA_PATH = RUNTIME_DIR / "chroma"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        extra="ignore",
    )

    openrouter_api_key: SecretStr = SecretStr("")
    openrouter_model: str = "openrouter/free"
    provider_order: str = "gemini,groq,openrouter"
    gemini_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")
    gemini_model: str = ""
    groq_model: str = ""
    customer_id: str = "MindBank"
    onnx_threads: int = 2
    embedding_batch_size: int = 16
    duckdb_memory_limit: str = "512MB"
    duckdb_threads: int = 2
    max_llm_requests: int = 6
    max_sql_rows: int = 200
    max_workflow_seconds: int = 180
    max_retrieved_chunks: int = 5
    reviewer_token: SecretStr = SecretStr("")


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def get_customer_config() -> dict:
    settings = get_settings()

    if settings.customer_id != "mindbank":
        raise ValueError("Unsupported customer")

    path = ROOT / "configs" / "mindbank.yaml"

    with path.open(encoding="utf-8") as file:
        return yaml.safe_load(file)


def initialize_directories() -> None:
    for path in (
        RUNTIME_DIR,
        MODEL_DIR,
        CHROMA_PATH,
        DATA_DIR / "synthetic",
        DATA_DIR / "policies",
        DATA_DIR / "ground_truth",
    ):
        path.mkdir(parents=True, exist_ok=True)
