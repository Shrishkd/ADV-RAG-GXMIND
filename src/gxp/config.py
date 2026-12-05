import os
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import BaseModel, ConfigDict
import yaml


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GXP_", env_file=".env", extra="ignore")
    database_path: Path = Path("storage/gxp.sqlite3")
    seed: int = 42
    context_length: int = Field(default=4096, gt=0)
    registry_path: Path = Path("config/model_registry.yaml")
    thresholds_path: Path = Path("config/thresholds.yaml")
    llama_server: Path = Path("models/bin-win/llama-server.exe" if os.name=="nt" else "models/bin/llama-server")
    threads: int = Field(default=6, gt=0)


class Thresholds(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    min_top_score: float = Field(ge=0, le=1)
    min_chunk_score: float = Field(ge=0, le=1)
    min_supporting_chunks: int = Field(ge=1, le=20)

    @classmethod
    def load(cls, path):
        return cls.model_validate(yaml.safe_load(path.read_text("utf-8"))).model_dump()


def load_settings() -> Settings:
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        TOKENIZERS_PARALLELISM="false",
    )
    return Settings()
