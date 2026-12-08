from functools import lru_cache
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "BimaRakshak AI API"
    APP_ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"

    SUPABASE_URL: str = ""
    SUPABASE_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    DATABASE_URL: str = ""

    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    FRONTEND_ORIGIN: str = "http://localhost:5173"
    FRONTEND_ORIGIN_REGEX: str = ""
    OPEN_METEO_BASE_URL: str = "https://api.open-meteo.com/v1/forecast"
    OPEN_METEO_ARCHIVE_URL: str = "https://archive-api.open-meteo.com/v1/archive"
    NDVI_PROVIDER: str = "simulated"
    MICROSHIELD_FASTTRACK_LIMIT: float = 15000.0
    LLM_PROVIDER: str = "openai"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_API_KEY: str = ""

    LOCAL_UPLOAD_DIR: str = "uploads"
    ML_ARTIFACTS_DIR: str = "app/ml/artifacts"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        secret = (self.JWT_SECRET or "").strip()
        if (self.APP_ENV or "").lower() == "production":
            if not secret or len(secret) < 16 or secret in {"changeme", "secret", "replace-with-strong-random-64-char-secret"}:
                raise ValueError(
                    "JWT_SECRET environment variable must be set to a strong secret (>= 16 chars) when APP_ENV=production."
                )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
