import os
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GXP_", env_file=".env", extra="ignore")
    database_path: Path = Path("storage/gxp.sqlite3")
    seed: int = 42
    context_length: int = Field(default=4096, gt=0)
    registry_path: Path = Path("config/model_registry.yaml")
    thresholds_path: Path = Path("config/thresholds.yaml")
    llama_server: Path = Path("llama-server")
    threads: int = Field(default=6, gt=0)


def load_settings() -> Settings:
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        TOKENIZERS_PARALLELISM="false",
    )
    return Settings()
