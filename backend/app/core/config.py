from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/hr_rag"
    REDIS_URL: str = "redis://localhost:6379/0"
    GEMINI_API_KEY: str = ""
    JWT_SECRET: str = "dev-secret-change-me-in-production-32bytes"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60
    CHAT_RATE_LIMIT_PER_MINUTE: int = 10
    CHAT_RATE_LIMIT_WINDOW_SECONDS: int = 60
    DAILY_TOKEN_BUDGET_PER_USER: int = 50000

    GEMINI_CHAT_MODELS: list[str] = [
        "gemini-4-hydrogen",
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.1-flash-lite",
    ]
    GEMINI_SUMMARY_MODELS: list[str] = [
        "gemini-3.5-flash-lite",
        "gemini-2.5-flash-lite",
    ]
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    GEMINI_TIMEOUT_SECONDS: int = 30

    RAG_SIMILARITY_THRESHOLD: float = 0.55
    RAG_TOP_K: int = 4

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
