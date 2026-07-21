from functools import lru_cache

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# pydantic-settings parses .env into this module's own Settings fields only — it never
# populates os.environ, so third-party SDKs that read env vars directly (e.g. langsmith's
# LANGSMITH_TRACING/LANGSMITH_API_KEY) never see values that only exist in .env. Loading it
# here too puts every .env key into the real process environment for anyone to read.
load_dotenv()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str

    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_minutes: int = 10080
    patient_access_token_expire_minutes: int = 1440

    file_encryption_key: str

    upload_dir: str = "./uploads"
    max_upload_mb: int = 15

    gemini_api_key: str
    gemini_model: str = "gemini-2.5-flash"

    tavily_api_key: str | None = None

    frontend_origin: str = "http://localhost:5173"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
