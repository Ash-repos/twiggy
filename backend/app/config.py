import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Tuple

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
DATASET_DIR = (BASE_DIR / "dataset") if (BASE_DIR / "dataset").exists() else (PROJECT_ROOT / "dataset")

# Load .env from backend/ or repo root if present; real runtime os.environ always wins (override=False)
load_dotenv(BASE_DIR / ".env", override=False)
load_dotenv(PROJECT_ROOT / ".env", override=False)

CITY_COORDS: Dict[str, Tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "bangalore": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "new delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}

DEFAULT_CITY = "Bengaluru"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_city_coords(city: str) -> Tuple[float, float]:
    key = (city or DEFAULT_CITY).strip().lower()
    return CITY_COORDS.get(key, CITY_COORDS["bengaluru"])


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BASE_DIR / ".env"), str(PROJECT_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    public_base_url: str = ""
    cors_origins: str = ""
    enable_api_docs: bool = False
    enable_eval_endpoint: bool = False
    eval_api_key: str = ""
    enable_order_advance_endpoint: bool = False
    confirmation_ttl_seconds: int = 300
    high_value_threshold_inr: int = 2000
    token_ttl_days: int = 30

    def _env(self, *names: str, fallback: str = "") -> str:
        """Read live runtime os.environ first so platform-injected vars always resolve at runtime."""
        for name in names:
            val = os.environ.get(name, "").strip()
            if val:
                return val
        return (fallback or "").strip()

    def _bool_env(self, name: str, fallback: bool = False) -> bool:
        raw = os.environ.get(name)
        if raw is None or not raw.strip():
            return bool(fallback)
        return raw.strip().lower() in ("1", "true", "yes", "on")

    @property
    def raw_database_url(self) -> str:
        # Support DATABASE_URL plus Vercel/Supabase integration aliases
        return self._env(
            "DATABASE_URL",
            "POSTGRES_URL",
            "POSTGRES_URL_NON_POOLING",
            "SUPABASE_DB_URL",
            fallback=self.database_url,
        )

    @property
    def sqlalchemy_database_url(self) -> str:
        url = self.raw_database_url
        if not url:
            raise RuntimeError(
                "DATABASE_URL is not set in runtime environment. "
                "Set DATABASE_URL (or POSTGRES_URL) to your Supabase PostgreSQL URI."
            )
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+psycopg://", 1)
        if url.startswith("postgresql://") and "+psycopg" not in url:
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        if not url.startswith("postgresql+psycopg://"):
            raise RuntimeError("DATABASE_URL must be a Supabase/PostgreSQL URI (postgresql://...).")
        return url

    @property
    def is_supabase_pooler(self) -> bool:
        url = self.raw_database_url.lower()
        return "pooler.supabase.com" in url or ":6543/" in url

    @property
    def resolved_gemini_api_key(self) -> str:
        return self._env("GEMINI_API_KEY", "GOOGLE_API_KEY", fallback=self.gemini_api_key)

    @property
    def resolved_gemini_model(self) -> str:
        return self._env("GEMINI_MODEL", fallback=self.gemini_model) or "gemini-3.5-flash-lite"

    @property
    def cors_origin_list(self) -> list[str]:
        raw = self._env("CORS_ORIGINS", fallback=self.cors_origins)
        # Never allow wildcard origins when allow_credentials=True
        origins = [o.strip().rstrip("/") for o in raw.split(",") if o.strip() and o.strip() != "*"]
        for env_key in ("VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_URL"):
            host = os.environ.get(env_key, "").strip().rstrip("/")
            if host:
                origins.append(host if host.startswith(("http://", "https://")) else f"https://{host}")
        return list(dict.fromkeys(origins))

    @property
    def api_docs_enabled(self) -> bool:
        return self._bool_env("ENABLE_API_DOCS", fallback=self.enable_api_docs)

    @property
    def eval_endpoint_enabled(self) -> bool:
        return self._bool_env("ENABLE_EVAL_ENDPOINT", fallback=self.enable_eval_endpoint)

    @property
    def resolved_eval_api_key(self) -> str:
        return self._env("EVAL_API_KEY", fallback=self.eval_api_key)

    @property
    def order_advance_enabled(self) -> bool:
        return self._bool_env("ENABLE_ORDER_ADVANCE_ENDPOINT", fallback=self.enable_order_advance_endpoint)

    @property
    def resolved_backend_base_url(self) -> str:
        pub = self._env("PUBLIC_BASE_URL", fallback=self.public_base_url).rstrip("/")
        if pub:
            return pub
        for env_key in ("VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_URL"):
            host = os.environ.get(env_key, "").strip().rstrip("/")
            if host:
                return host if host.startswith(("http://", "https://")) else f"https://{host}"
        return ""

    @property
    def canonical_mcp_url(self) -> str:
        base = self.resolved_backend_base_url
        return f"{base}/mcp" if base else "/mcp"

    def validate_startup(self) -> None:
        _ = self.sqlalchemy_database_url
        if not self.resolved_gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not set in runtime environment.")


settings = Settings()
