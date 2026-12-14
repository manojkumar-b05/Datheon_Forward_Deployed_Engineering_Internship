from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # .../backend


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="VEXORA_", extra="ignore")

    app_name: str = "Vexora"
    version: str = "1.0.0"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    data_dir: Path = BASE_DIR / "data"

    # Access control: API key -> clearance tier (1 public .. 4 restricted)
    api_keys: dict[str, int] = {
        "viewer-key": 1,
        "analyst-key": 2,
        "manager-key": 3,
        "admin-key": 4,
    }

    # Authentication (accounts, signup, tokens)
    secret_key: str | None = None  # if unset, a random key is generated once and stored in data/secret.key
    token_ttl_minutes: int = 480
    allow_signup: bool = True
    signup_rate_limit: int = 10  # signups per IP per hour
    login_max_attempts: int = 5
    lockout_minutes: int = 5
    admin_email: str | None = None  # optional: seed an admin account at startup
    admin_password: str | None = None

    # Embeddings (tuned for 8 GB RAM, CPU only)
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_batch_size: int = 16
    embedding_max_seq_length: int = 256

    # Chunking
    chunking_mode: str = "recursive"  # or "semantic"
    chunk_size_tokens: int = 200
    chunk_overlap_tokens: int = 40
    semantic_threshold: float = 0.35
    semantic_min_tokens: int = 60
    csv_rows_per_segment: int = 10

    # Vector store
    collection_name: str = "vexora_chunks"
    chroma_insert_batch: int = 256

    # Limits / runtime
    max_upload_mb: int = 25
    memory_guard_mb: int = 5000
    ingest_inline: bool = False  # run ingestion synchronously (used by tests)

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def chroma_dir(self) -> Path:
        return self.data_dir / "chroma"

    @property
    def benchmark_dir(self) -> Path:
        return self.data_dir / "benchmarks"

    @property
    def sqlite_path(self) -> Path:
        return self.data_dir / "vexora.db"


@lru_cache
def get_settings() -> Settings:
    return Settings()
