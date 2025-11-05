"""Configuration management using Pydantic settings."""

from pydantic_settings import BaseSettings
from typing import Literal


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 4
    debug: bool = False

    # AI Configuration
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    default_ai_provider: Literal["anthropic", "openai"] = "anthropic"

    # Dask Configuration
    dask_scheduler_address: str = "tcp://localhost:8786"
    dask_n_workers: int = 4
    dask_threads_per_worker: int = 2
    dask_memory_limit: str = "4GB"

    # Processing Limits
    max_file_size_mb: int = 500
    max_chunk_size: int = 10000
    max_concurrent_jobs: int = 10

    # Redis Configuration
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0

    # Logging
    log_level: str = "INFO"
    log_file: str = "logs/dataforge.log"

    class Config:
        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()
