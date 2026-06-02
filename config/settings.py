from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent.parent

# Force-load .env with override=True so .env values take priority over
# any empty/stale variables already present in os.environ
load_dotenv(ROOT_DIR / ".env", override=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
    )

    anthropic_api_key: str
    stripe_secret_key: str
    stripe_success_url: str = "http://localhost:8501/?payment=success"
    stripe_cancel_url: str = "http://localhost:8501/?payment=cancel"
    catalog_path: str = str(ROOT_DIR / "products.json")
    # True → usa il catalogo locale curato (products.json) come sorgente primaria.
    # False → usa RapidAPI/DummyJSON (vecchio comportamento).
    use_local_catalog: bool = True
    llm_model: str = "claude-sonnet-4-6"
    max_tokens: int = 800
    top_k_results: int = 5
    merchant_api_url: str = "https://dummyjson.com"
    merchant_api_timeout: int = 10
    rapidapi_key: str = ""
    rapidapi_host: str = "real-time-product-search.p.rapidapi.com"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
