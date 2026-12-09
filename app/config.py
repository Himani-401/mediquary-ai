from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    groq_timeout_seconds: float = 30.0
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    max_upload_bytes: int = 10 * 1024 * 1024
    chunk_size: int = 700
    chunk_overlap: int = 100
    retrieval_k: int = 5


settings = Settings()
