from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./opero.db"
    secret_key: str
    access_token_expire_minutes: int = 60
    frontend_origin: str = "http://localhost:3000"
    allow_demo_role_registration: bool = False
    rate_limit_enabled: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @field_validator("secret_key")
    @classmethod
    def _secret_key_must_be_real(cls, value: str) -> str:
        if not value.strip() or value.startswith("replace-with"):
            raise ValueError("SECRET_KEY має бути випадковим рядком, а не прикладом із .env.example")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()