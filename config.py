"""Environment-driven settings. Every value has a local-development default except secrets in production."""
import os
from functools import lru_cache


class Settings:
    def __init__(self) -> None:
        self.app_env = os.getenv("APP_ENV", "development")
        self.database_url = os.getenv(
            "DATABASE_URL", "postgresql+psycopg2://fitguide:fitguide@localhost:5432/fitguide"
        )
        self.jwt_secret = os.getenv("JWT_SECRET", "")
        self.jwt_expire_minutes = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
        self.llm_api_key = os.getenv("LLM_API_KEY", "")
        self.llm_model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.llm_base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
        self.cors_origins = [
            origin.strip()
            for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
            if origin.strip()
        ]
        self.demo_password = os.getenv("DEMO_PASSWORD", "FitGuide-Demo-2026")
        if not self.jwt_secret:
            if self.app_env == "production":
                raise RuntimeError("JWT_SECRET must be set when APP_ENV=production")
            # Development-only fallback so the app starts locally; never used in production.
            self.jwt_secret = "dev-only-insecure-secret-change-me"


@lru_cache
def get_settings() -> Settings:
    return Settings()
