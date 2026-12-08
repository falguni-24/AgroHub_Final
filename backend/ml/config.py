import os
from functools import lru_cache
from pydantic_settings import BaseSettings

_ML_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(_ML_DIR)
_DEFAULT_DB = f"sqlite:///{os.path.join(_BACKEND_DIR, 'agriculture.db')}"


class Settings(BaseSettings):
    # Database
    database_url: str = _DEFAULT_DB

    # APIs
    openweathermap_api_key: str = "dummy"
    news_api_key: str = "dummy"
    gnews_api_key: str = "dummy"

    # JWT
    secret_key: str = "agrohub-agritech-secret-key-2026"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    # Server
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8000

    # External APIs
    agmarknet_api_base: str = "https://agmarknet.gov.in/api"
    datagov_api_base: str = "https://data.gov.in/api"

    class Config:
        env_file = os.path.join(_ML_DIR, ".env")
        case_sensitive = False


@lru_cache()
def get_settings():
    return Settings()
