from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    app_env: str = "development"
    secret_key: str = "change-this-in-production"

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/ai_search"

    # Redis
    redis_url: str = "redis://redis:6379"

    # AI APIs
    cohere_api_key: str = ""
    groq_api_key: str = ""
    groq_model: str = "llama3-8b-8192"

    # Hybrid search weights
    vector_weight: float = 0.7
    bm25_weight: float = 0.3
    top_k_results: int = 5

    # Storage
    faiss_index_path: str = "./storage/faiss_index"

    # Upload
    max_upload_size_mb: int = 20
    allowed_extensions: str = "pdf,txt,md,py,js,ts"

    @property
    def allowed_ext_list(self) -> list[str]:
        return self.allowed_extensions.split(",")

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()