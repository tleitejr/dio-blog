from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./swiftbank.db"
    jwt_secret: SecretStr
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    cors_origins: list[str] = ["http://localhost:3000"]
    environment: str = "development"

    @field_validator("access_token_expire_minutes")
    @classmethod
    def positive_expiration(cls, value: int) -> int:
        if value < 1:
            raise ValueError("access_token_expire_minutes must be positive")
        return value

    @field_validator("jwt_algorithm")
    @classmethod
    def supported_algorithm(cls, value: str) -> str:
        if value not in {"HS256", "HS384", "HS512"}:
            raise ValueError("Only HMAC JWT algorithms are supported")
        return value

    @field_validator("jwt_secret")
    @classmethod
    def strong_jwt_secret(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode("utf-8")) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 bytes")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


settings = Settings()
